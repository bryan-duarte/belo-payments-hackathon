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
    await backend.publish(_event(1))
    assert (await anext(first)).payload["seq"] == 1
    assert (await anext(second)).payload["seq"] == 1
    await first.aclose()
    await second.aclose()


async def test_full_queue_drops_the_oldest_event_without_blocking() -> None:
    backend = InMemorySseBackend(queue_size=2)
    subscription = backend.subscribe(CHANNEL)
    for sequence in (1, 2, 3):
        await backend.publish(_event(sequence))
    assert (await anext(subscription)).payload["seq"] == 2
    assert (await anext(subscription)).payload["seq"] == 3
    await subscription.aclose()


async def test_closed_subscription_is_removed() -> None:
    backend = InMemorySseBackend()
    subscription = backend.subscribe(CHANNEL)
    await subscription.aclose()
    assert CHANNEL not in backend._subscribers
