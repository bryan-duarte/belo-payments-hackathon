import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from contracts.realtime import RealtimeEvent
from core.config import DbSettings
from core.db import Pools, to_sync_dsn
from modules.realtime import PostgresNotifyBackend

DELIVERY_TIMEOUT_SECONDS = 5


def _backend(pools: Pools) -> PostgresNotifyBackend:
    return PostgresNotifyBackend(
        pools.product.sessionmaker,
        listen_dsn=to_sync_dsn(DbSettings().product_url),
        retention=timedelta(hours=1),
    )


async def test_event_published_by_one_process_reaches_another(pools: Pools) -> None:
    publisher, listener = _backend(pools), _backend(pools)
    await publisher.start()
    await listener.start()
    channel = f"run:{uuid4()}"
    subscription = listener.subscribe(channel)
    try:
        big_payload = {"text": "x" * 20_000}
        await publisher.publish(
            RealtimeEvent(channel=channel, type="step", payload=big_payload, at=datetime.now(UTC))
        )
        received = await asyncio.wait_for(anext(subscription), DELIVERY_TIMEOUT_SECONDS)
        assert received.type == "step"
        assert received.payload == big_payload
    finally:
        await subscription.aclose()
        await publisher.stop()
        await listener.stop()


async def test_subscribers_of_other_channels_get_nothing(pools: Pools) -> None:
    backend = _backend(pools)
    await backend.start()
    subscription = backend.subscribe(f"run:{uuid4()}")
    try:
        await backend.publish(
            RealtimeEvent(channel="run:other", type="step", payload={}, at=datetime.now(UTC))
        )
        try:
            await asyncio.wait_for(anext(subscription), 0.5)
            raise AssertionError("received an event for another channel")
        except TimeoutError:
            pass
    finally:
        await subscription.aclose()
        await backend.stop()
