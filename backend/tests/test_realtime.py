import asyncio
from datetime import UTC, datetime

from contracts.realtime import RealtimeEvent
from modules.realtime import InMemorySseBackend

CHANNEL = "run:test"


def _event(sequence: int) -> RealtimeEvent:
    return RealtimeEvent(
        channel=CHANNEL, type="step", payload={"seq": sequence}, at=datetime.now(UTC)
    )


async def test_every_subscriber_receives_a_published_event() -> None:
    backend = InMemorySseBackend()
    first, second = backend.subscribe(CHANNEL), backend.subscribe(CHANNEL)
    first_next = asyncio.ensure_future(anext(first))
    second_next = asyncio.ensure_future(anext(second))
    await asyncio.sleep(0)
    await backend.publish(_event(1))
    received = await asyncio.gather(first_next, second_next)
    assert [event.payload["seq"] for event in received] == [1, 1]
    await first.aclose()
    await second.aclose()


async def test_full_queue_drops_the_oldest_event_without_blocking() -> None:
    backend = InMemorySseBackend(queue_size=2)
    subscriber = backend.subscribe(CHANNEL)
    first_next = asyncio.ensure_future(anext(subscriber))
    await asyncio.sleep(0)
    await backend.publish(_event(1))
    assert (await first_next).payload["seq"] == 1
    for sequence in (2, 3, 4):
        await backend.publish(_event(sequence))
    assert (await anext(subscriber)).payload["seq"] == 3
    assert (await anext(subscriber)).payload["seq"] == 4
    await subscriber.aclose()


async def test_closed_subscriber_is_removed() -> None:
    backend = InMemorySseBackend()
    subscriber = backend.subscribe(CHANNEL)
    pending = asyncio.ensure_future(anext(subscriber))
    await asyncio.sleep(0)
    await backend.publish(_event(1))
    await pending
    await subscriber.aclose()
    assert CHANNEL not in backend._subscribers
