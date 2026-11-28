from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from contracts.events import DomainEvent, DomainEventType

if TYPE_CHECKING:
    from modules.events.service import EventBusService

EventHandler = Callable[[DomainEvent], Awaitable[None]]


class EventsClient:
    def __init__(self, service: "EventBusService") -> None:
        self._service = service

    async def publish(self, event: DomainEvent) -> None:
        await self._service.publish(event)

    def subscribe(
        self,
        name: str,
        handler: EventHandler,
        types: frozenset[DomainEventType] | None = None,
    ) -> None:
        self._service.subscribe(name, handler, types)
