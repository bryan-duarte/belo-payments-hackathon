from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.events import DomainEvent
from core.logging_config import get_logger
from modules.audit.models import AuditOutboxRow

LAST_ERROR_MAX_CHARS = 500

logger = get_logger(__name__)

EventSink = Callable[[DomainEvent], Awaitable[None]]


class AuditOutboxRepository:
    """Events the bus handed to audit, kept in the product DB until the relay copies them."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def enqueue(self, event: DomainEvent) -> None:
        statement = (
            insert(AuditOutboxRow)
            .values(
                event_id=event.event_id,
                owner_id=event.owner_id,
                event=event.model_dump(mode="json"),
            )
            .on_conflict_do_nothing(index_elements=[AuditOutboxRow.event_id])
        )
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)

    async def drain(self, batch_size: int, sink: EventSink) -> int:
        """Hand the oldest undelivered events to `sink`, in order.

        Rows stay locked (SKIP LOCKED for other replicas) until the batch ends. The first
        failure stops the batch so the chain keeps arrival order; that row is retried next pass.
        """
        delivered = 0
        async with self._sessionmaker() as session, session.begin():
            rows = (
                await session.scalars(
                    select(AuditOutboxRow)
                    .where(AuditOutboxRow.delivered_at.is_(None))
                    .order_by(AuditOutboxRow.id)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
            ).all()
            for row in rows:
                try:
                    await sink(DomainEvent.model_validate(row.event, strict=False))
                except Exception as error:
                    row.attempts += 1
                    row.last_error = repr(error)[:LAST_ERROR_MAX_CHARS]
                    logger.warning(
                        "audit_outbox_delivery_failed",
                        event_id=str(row.event_id),
                        attempts=row.attempts,
                        error=row.last_error,
                    )
                    break
                row.delivered_at = datetime.now(UTC)
                delivered += 1
        return delivered

    async def pending_count(self) -> int:
        async with self._sessionmaker() as session:
            pending = await session.scalar(
                select(func.count())
                .select_from(AuditOutboxRow)
                .where(AuditOutboxRow.delivered_at.is_(None))
            )
        return pending or 0
