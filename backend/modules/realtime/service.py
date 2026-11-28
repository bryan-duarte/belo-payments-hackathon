from contracts.realtime import RealtimeEvent
from core.logging_config import get_logger
from modules.realtime.memory_backend import RealtimeBackend, Subscription

logger = get_logger(__name__)


class RealtimeService:
    def __init__(self, backend: RealtimeBackend) -> None:
        self._backend = backend

    async def start(self) -> None:
        await self._backend.start()

    async def stop(self) -> None:
        await self._backend.stop()

    async def publish(self, event: RealtimeEvent) -> None:
        try:
            await self._backend.publish(event)
        except Exception:
            logger.exception("realtime_publish_failed", channel=event.channel, type=event.type)

    def subscribe(self, channel: str) -> Subscription:
        return self._backend.subscribe(channel)
