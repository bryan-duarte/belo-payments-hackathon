import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

from clients.realtime import RealtimeClient, RealtimeSubscription
from contracts.events import DomainEvent, DomainEventType
from contracts.realtime import RealtimeEvent
from core.logging_config import get_logger

logger = get_logger(__name__)

EventHandler = Callable[[DomainEvent], Awaitable[None]]
INBOX_EVENT_TYPE = "domain_event"


def inbox_channel(owner_id: UUID) -> str:
    return f"inbox:{owner_id}"


@dataclass(frozen=True)
class _Subscriber:
    name: str
    handler: EventHandler
    types: frozenset[DomainEventType] | None

    def wants(self, event: DomainEvent) -> bool:
        return self.types is None or event.type in self.types


class EventBusService:
    """In-process fan-out of domain events.

    Every event goes to the owner's realtime inbox channel, then to each subscriber whose
    filter matches. Subscribers run concurrently and a failing subscriber never fails the
    publisher. Handlers must be quick: anything slow or that must survive a restart (webhook
    deliveries, audit copies) belongs in the subscriber's own outbox table.
    """

    def __init__(self, realtime: RealtimeClient) -> None:
        self._realtime = realtime
        self._subscribers: list[_Subscriber] = []

    def subscribe(
        self,
        name: str,
        handler: EventHandler,
        types: frozenset[DomainEventType] | None = None,
    ) -> None:
        self._subscribers.append(_Subscriber(name=name, handler=handler, types=types))
        logger.info("event_subscriber_registered", subscriber=name)

    def follow_inbox(self, owner_id: UUID) -> RealtimeSubscription:
        return self._realtime.subscribe(inbox_channel(owner_id))

    async def publish(self, event: DomainEvent) -> None:
        await self._realtime.publish(
            RealtimeEvent(
                channel=inbox_channel(event.owner_id),
                type=INBOX_EVENT_TYPE,
                payload=event.model_dump(mode="json"),
                at=event.occurred_at,
            )
        )
        matching = [subscriber for subscriber in self._subscribers if subscriber.wants(event)]
        if not matching:
            return
        await asyncio.gather(*(self._deliver(subscriber, event) for subscriber in matching))

    async def _deliver(self, subscriber: _Subscriber, event: DomainEvent) -> None:
        try:
            await subscriber.handler(event)
        except Exception:
            logger.exception(
                "event_subscriber_failed",
                subscriber=subscriber.name,
                event_type=event.type.value,
                event_id=str(event.event_id),
            )
