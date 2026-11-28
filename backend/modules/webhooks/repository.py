from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import Select, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.webhooks import DeliveryStatus, WebhookDelivery, WebhookFormat
from modules.webhooks.models import WebhookDeliveryRow, WebhookRow

ERROR_MAX_CHARS = 500


@dataclass(frozen=True)
class ClaimedDelivery:
    """A delivery the dispatcher holds a lease on, with what it needs to send it."""

    id: UUID
    attempts: int
    event: dict[str, object]
    url: str
    format: WebhookFormat
    secret: str


@dataclass(frozen=True)
class NewDelivery:
    webhook_id: UUID
    owner_id: UUID
    event_id: UUID
    event_type: str
    event: dict[str, object]


class WebhooksRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def add(self, row: WebhookRow) -> WebhookRow:
        async with self._sessionmaker() as session, session.begin():
            session.add(row)
            await session.flush()
            await session.refresh(row)
        return row

    async def list_for_owner(self, owner_id: UUID) -> list[WebhookRow]:
        async with self._sessionmaker() as session:
            rows = await session.scalars(
                select(WebhookRow)
                .where(WebhookRow.owner_id == owner_id)
                .order_by(WebhookRow.created_at)
            )
            return list(rows)

    async def get(self, owner_id: UUID, webhook_id: UUID) -> WebhookRow | None:
        async with self._sessionmaker() as session:
            return await session.scalar(_owned(owner_id, webhook_id))

    async def update(
        self, owner_id: UUID, webhook_id: UUID, changes: dict[str, object]
    ) -> WebhookRow | None:
        async with self._sessionmaker() as session, session.begin():
            row = await session.scalar(_owned(owner_id, webhook_id).with_for_update())
            if row is None:
                return None
            for field, value in changes.items():
                setattr(row, field, value)
            await session.flush()
            await session.refresh(row)
        return row

    async def delete(self, owner_id: UUID, webhook_id: UUID) -> bool:
        async with self._sessionmaker() as session, session.begin():
            row = await session.scalar(_owned(owner_id, webhook_id))
            if row is None:
                return False
            await session.delete(row)
        return True

    async def subscribed_webhook_ids(self, owner_id: UUID, event_type: str) -> list[UUID]:
        async with self._sessionmaker() as session:
            ids = await session.scalars(
                select(WebhookRow.id).where(
                    WebhookRow.owner_id == owner_id,
                    WebhookRow.active,
                    WebhookRow.event_types.contains([event_type]),
                )
            )
            return list(ids)

    async def enqueue(self, deliveries: list[NewDelivery]) -> int:
        if not deliveries:
            return 0
        statement = (
            insert(WebhookDeliveryRow)
            .values(
                [
                    {
                        "webhook_id": delivery.webhook_id,
                        "owner_id": delivery.owner_id,
                        "event_id": delivery.event_id,
                        "event_type": delivery.event_type,
                        "event": delivery.event,
                        "status": DeliveryStatus.PENDING.value,
                        "next_attempt_at": func.now(),
                    }
                    for delivery in deliveries
                ]
            )
            .on_conflict_do_nothing(index_elements=["webhook_id", "event_id"])
            .returning(WebhookDeliveryRow.id)
        )
        async with self._sessionmaker() as session, session.begin():
            inserted = await session.scalars(statement)
            return len(list(inserted))

    async def claim_due(self, limit: int, lease: timedelta) -> list[ClaimedDelivery]:
        """Lease up to `limit` due deliveries.

        `FOR UPDATE SKIP LOCKED` lets several replicas claim in parallel without double sends.
        The lease pushes `next_attempt_at` forward so a crash mid-send retries after it expires.
        """
        async with self._sessionmaker() as session, session.begin():
            due = (
                select(WebhookDeliveryRow.id)
                .where(
                    WebhookDeliveryRow.status == DeliveryStatus.PENDING.value,
                    WebhookDeliveryRow.next_attempt_at <= func.now(),
                )
                .order_by(WebhookDeliveryRow.next_attempt_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            claimed_rows = await session.scalars(
                update(WebhookDeliveryRow)
                .where(WebhookDeliveryRow.id.in_(due.scalar_subquery()))
                .values(
                    attempts=WebhookDeliveryRow.attempts + 1,
                    next_attempt_at=func.now() + lease,
                )
                .returning(WebhookDeliveryRow)
            )
            claimed = list(claimed_rows)
            if not claimed:
                return []
            webhooks = {
                row.id: row
                for row in await session.scalars(
                    select(WebhookRow).where(
                        WebhookRow.id.in_({delivery.webhook_id for delivery in claimed})
                    )
                )
            }
        return [
            ClaimedDelivery(
                id=delivery.id,
                attempts=delivery.attempts,
                event=delivery.event,
                url=webhooks[delivery.webhook_id].url,
                format=WebhookFormat(webhooks[delivery.webhook_id].format),
                secret=webhooks[delivery.webhook_id].secret,
            )
            for delivery in claimed
            if delivery.webhook_id in webhooks
        ]

    async def mark_succeeded(self, delivery_id: UUID, response_status: int) -> None:
        await self._set(
            delivery_id,
            status=DeliveryStatus.SUCCEEDED.value,
            response_status=response_status,
            last_error=None,
            next_attempt_at=None,
            delivered_at=func.now(),
        )

    async def mark_retry(
        self, delivery_id: UUID, response_status: int | None, error: str, retry_at: datetime
    ) -> None:
        await self._set(
            delivery_id,
            response_status=response_status,
            last_error=error[:ERROR_MAX_CHARS],
            next_attempt_at=retry_at,
        )

    async def mark_failed(self, delivery_id: UUID, response_status: int | None, error: str) -> None:
        await self._set(
            delivery_id,
            status=DeliveryStatus.FAILED.value,
            response_status=response_status,
            last_error=error[:ERROR_MAX_CHARS],
            next_attempt_at=None,
        )

    async def deliveries(
        self, owner_id: UUID, webhook_id: UUID, limit: int
    ) -> list[WebhookDelivery]:
        async with self._sessionmaker() as session:
            rows = await session.scalars(
                select(WebhookDeliveryRow)
                .where(
                    WebhookDeliveryRow.owner_id == owner_id,
                    WebhookDeliveryRow.webhook_id == webhook_id,
                )
                .order_by(WebhookDeliveryRow.created_at.desc(), WebhookDeliveryRow.id)
                .limit(limit)
            )
            return [_to_delivery(row) for row in rows]

    async def _set(self, delivery_id: UUID, **values: object) -> None:
        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                update(WebhookDeliveryRow)
                .where(WebhookDeliveryRow.id == delivery_id)
                .values(**values)
            )


def _owned(owner_id: UUID, webhook_id: UUID) -> Select[tuple[WebhookRow]]:
    return select(WebhookRow).where(WebhookRow.id == webhook_id, WebhookRow.owner_id == owner_id)


def _to_delivery(row: WebhookDeliveryRow) -> WebhookDelivery:
    return WebhookDelivery(
        id=row.id,
        webhook_id=row.webhook_id,
        event_id=row.event_id,
        event_type=row.event_type,
        summary=str(row.event.get("summary", "")),
        status=DeliveryStatus(row.status),
        attempts=row.attempts,
        response_status=row.response_status,
        last_error=row.last_error,
        next_attempt_at=row.next_attempt_at,
        created_at=row.created_at,
        delivered_at=row.delivered_at,
    )
