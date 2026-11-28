import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Protocol

from contracts.realtime import RealtimeEvent
from core.logging_config import get_logger

logger = get_logger(__name__)

SUBSCRIBER_QUEUE_SIZE = 256


class RealtimeBackend(Protocol):
    async def publish(self, event: RealtimeEvent) -> None: ...

    def subscribe(self, channel: str) -> AsyncIterator[RealtimeEvent]: ...


class InMemorySseBackend:
    def __init__(self, queue_size: int = SUBSCRIBER_QUEUE_SIZE) -> None:
        self._queue_size = queue_size
        self._subscribers: defaultdict[str, set[asyncio.Queue[RealtimeEvent]]] = defaultdict(set)

    async def publish(self, event: RealtimeEvent) -> None:
        for queue in tuple(self._subscribers.get(event.channel, ())):
            _put_dropping_oldest(queue, event)

    async def subscribe(self, channel: str) -> AsyncIterator[RealtimeEvent]:
        queue: asyncio.Queue[RealtimeEvent] = asyncio.Queue(maxsize=self._queue_size)
        self._subscribers[channel].add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._unsubscribe(channel, queue)

    def _unsubscribe(self, channel: str, queue: asyncio.Queue[RealtimeEvent]) -> None:
        channel_queues = self._subscribers.get(channel)
        if channel_queues is None:
            return
        channel_queues.discard(queue)
        if not channel_queues:
            del self._subscribers[channel]


def _put_dropping_oldest(queue: asyncio.Queue[RealtimeEvent], event: RealtimeEvent) -> None:
    if queue.full():
        queue.get_nowait()
        logger.warning("realtime_event_dropped", channel=event.channel)
    queue.put_nowait(event)
