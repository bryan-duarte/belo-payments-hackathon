import asyncio
from datetime import timedelta

import psycopg
from sqlalchemy import cast, delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.types import Text

from contracts.realtime import RealtimeEvent
from core.logging_config import get_logger
from modules.realtime.memory_backend import InMemorySseBackend, Subscription
from modules.realtime.models import RealtimeEventRow

logger = get_logger(__name__)

PG_NOTIFY_CHANNEL = "belo_realtime"
RECONNECT_BACKOFF_SECONDS = (0.5, 1, 2, 5)
LISTEN_READY_TIMEOUT_SECONDS = 10


class PostgresNotifyBackend:
    """Fans realtime events out across API processes with Postgres LISTEN/NOTIFY.

    The event body lives in `realtime_events`; the notification carries only the
    row id because NOTIFY payloads are capped at 8000 bytes.
    """

    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        listen_dsn: str,
        retention: timedelta,
        local: InMemorySseBackend | None = None,
    ) -> None:
        self._sessionmaker = sessionmaker
        self._listen_dsn = listen_dsn
        self._retention = retention
        self._local = local or InMemorySseBackend()
        self._listen_task: asyncio.Task[None] | None = None
        self._listening = asyncio.Event()

    async def start(self) -> None:
        await self._prune()
        self._listen_task = asyncio.create_task(self._listen_forever())
        await asyncio.wait_for(self._listening.wait(), LISTEN_READY_TIMEOUT_SECONDS)

    async def stop(self) -> None:
        if self._listen_task is None:
            return
        self._listen_task.cancel()
        await asyncio.gather(self._listen_task, return_exceptions=True)
        self._listen_task = None

    async def publish(self, event: RealtimeEvent) -> None:
        statement = (
            insert(RealtimeEventRow)
            .values(
                channel=event.channel, type=event.type, payload=event.payload, created_at=event.at
            )
            .returning(RealtimeEventRow.id)
        )
        async with self._sessionmaker() as session, session.begin():
            event_id = await session.scalar(statement)
            await session.execute(select(func.pg_notify(PG_NOTIFY_CHANNEL, cast(event_id, Text))))

    def subscribe(self, channel: str) -> Subscription:
        return self._local.subscribe(channel)

    async def _listen_forever(self) -> None:
        attempt = 0
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(
                    self._listen_dsn, autocommit=True
                ) as connection:
                    await connection.execute(f"LISTEN {PG_NOTIFY_CHANNEL}")
                    self._listening.set()
                    attempt = 0
                    async for notification in connection.notifies():
                        await self._deliver(int(notification.payload))
            except asyncio.CancelledError:
                raise
            except Exception:
                delay = RECONNECT_BACKOFF_SECONDS[min(attempt, len(RECONNECT_BACKOFF_SECONDS) - 1)]
                attempt += 1
                logger.exception("realtime_listen_failed", retry_in_s=delay)
                await asyncio.sleep(delay)

    async def _deliver(self, event_id: int) -> None:
        async with self._sessionmaker() as session:
            row = await session.get(RealtimeEventRow, event_id)
        if row is None:
            return
        await self._local.publish(
            RealtimeEvent(
                channel=row.channel, type=row.type, payload=row.payload, at=row.created_at
            )
        )

    async def _prune(self) -> None:
        cutoff = func.now() - self._retention
        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                delete(RealtimeEventRow).where(RealtimeEventRow.created_at < cutoff)
            )
