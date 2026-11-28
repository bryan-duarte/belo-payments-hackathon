from typing import TYPE_CHECKING, Protocol

from contracts.realtime import RealtimeEvent

if TYPE_CHECKING:
    from modules.realtime.service import RealtimeService


class RealtimeSubscription(Protocol):
    def __aiter__(self) -> "RealtimeSubscription": ...

    async def __anext__(self) -> RealtimeEvent: ...

    async def aclose(self) -> None: ...


class RealtimeClient:
    def __init__(self, service: "RealtimeService") -> None:
        self._service = service

    async def start(self) -> None:
        await self._service.start()

    async def stop(self) -> None:
        await self._service.stop()

    async def publish(self, event: RealtimeEvent) -> None:
        await self._service.publish(event)

    def subscribe(self, channel: str) -> RealtimeSubscription:
        return self._service.subscribe(channel)
