from clients.events import EventsClient
from clients.realtime import RealtimeClient
from contracts.events import DomainEvent, DomainEventType
from modules.events import EventBusService
from modules.realtime import InMemorySseBackend, RealtimeService


class EventRecorder:
    """A real event bus with one subscriber that keeps every event it sees."""

    def __init__(self, realtime: RealtimeClient | None = None) -> None:
        self.published: list[DomainEvent] = []
        self.realtime = realtime or RealtimeClient(RealtimeService(InMemorySseBackend()))
        self.client = EventsClient(EventBusService(self.realtime))
        self.client.subscribe("test-recorder", self._record)

    async def _record(self, event: DomainEvent) -> None:
        self.published.append(event)

    def types(self) -> list[DomainEventType]:
        return [event.type for event in self.published]
