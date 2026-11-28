import asyncio
from collections import defaultdict
from collections.abc import Callable
from functools import partial
from typing import Protocol

from contracts.realtime import RealtimeEvent
from core.logging_config import get_logger

logger = get_logger(__name__)

SUBSCRIBER_QUEUE_SIZE = 256


class Subscription:
    def __init__(self, queue: asyncio.Queue[RealtimeEvent], on_close: Callable[[], None]) -> None:
        self._queue = queue
        self._on_close = on_close
        self._closed = False

    def __aiter__(self) -> "Subscription":
        return self

    async def __anext__(self) -> RealtimeEvent:
        if self._closed:
            raise StopAsyncIteration
        return await self._queue.get()

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._on_close()


class RealtimeBackend(Protocol):
    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    async def publish(self, event: RealtimeEvent) -> None: ...

    def subscribe(self, channel: str) -> Subscription: ...


class InMemorySseBackend:
    def __init__(self, queue_size: int = SUBSCRIBER_QUEUE_SIZE) -> None:
        self._queue_size = queue_size
        self._subscribers: defaultdict[str, set[asyncio.Queue[RealtimeEvent]]] = defaultdict(set)

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def publish(self, event: RealtimeEvent) -> None:
        for queue in tuple(self._subscribers.get(event.channel, ())):
            _put_dropping_oldest(queue, event)

    def subscribe(self, channel: str) -> Subscription:
        queue: asyncio.Queue[RealtimeEvent] = asyncio.Queue(maxsize=self._queue_size)
        self._subscribers[channel].add(queue)
        return Subscription(queue, partial(self._unsubscribe, channel, queue))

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
