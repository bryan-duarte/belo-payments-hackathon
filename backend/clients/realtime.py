from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from contracts.realtime import RealtimeEvent

if TYPE_CHECKING:
    from modules.realtime.service import RealtimeService


class RealtimeClient:
    def __init__(self, service: "RealtimeService") -> None:
        self._service = service

    async def publish(self, event: RealtimeEvent) -> None:
        await self._service.publish(event)

    def subscribe(self, channel: str) -> AsyncIterator[RealtimeEvent]:
        return self._service.subscribe(channel)
