from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import case, column, exists, func, or_, select, table, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.calendar import CalendarItem, CalendarItemDraft, CalendarItemStatus
from modules.calendar.errors import CalendarItemNotFoundError
from modules.calendar.models import CalendarItemRow

REPLANNED_FIELDS = ("title", "subject_key", "payee", "amount", "currency", "due_date", "details")
"""A replan refreshes these. The schedule fields keep a user edit and a run in progress."""
USERS = table("users", column("id"))
"""Only the id of the auth table, so the calendar module does not import the auth module."""


class CalendarRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def upsert(self, owner_id: UUID, draft: CalendarItemDraft) -> CalendarItem:
        values = draft.model_dump(exclude={"amount"})
        values["amount"] = draft.amount.amount if draft.amount else None
        values["currency"] = draft.amount.currency.value if draft.amount else None
        statement = insert(CalendarItemRow).values(
            owner_id=owner_id, status=CalendarItemStatus.SCHEDULED.value, **values
        )
        row = CalendarItemRow
        keeps_schedule = or_(row.user_edited, row.last_run_id.is_not(None))
        statement = statement.on_conflict_do_update(
            index_elements=["owner_id", "fingerprint"],
            set_={
                **{name: statement.excluded[name] for name in REPLANNED_FIELDS},
                "planned_date": case(
                    (row.user_edited, row.planned_date), else_=statement.excluded.planned_date
                ),
                "next_run_at": case(
                    (keeps_schedule, row.next_run_at), else_=statement.excluded.next_run_at
                ),
                "frequency_days": case(
                    (row.user_edited, row.frequency_days), else_=statement.excluded.frequency_days
                ),
                "updated_at": func.now(),
            },
        ).returning(CalendarItemRow)
        async with self._sessionmaker() as session, session.begin():
            return to_item(await session.scalar(statement))

    async def items(self, owner_id: UUID) -> list[CalendarItem]:
        query = (
            select(CalendarItemRow)
            .where(CalendarItemRow.owner_id == owner_id)
            .order_by(CalendarItemRow.created_at, CalendarItemRow.fingerprint)
        )
        async with self._sessionmaker() as session:
            return [to_item(row) for row in await session.scalars(query)]

    async def get(self, owner_id: UUID, item_id: UUID) -> CalendarItem:
        async with self._sessionmaker() as session:
            row = await session.scalar(_owned(owner_id, item_id))
        if row is None:
            raise CalendarItemNotFoundError(str(item_id))
        return to_item(row)

    async def change(self, owner_id: UUID, item_id: UUID, **values: object) -> CalendarItem:
        async with self._sessionmaker() as session, session.begin():
            row = await session.scalar(
                update(CalendarItemRow)
                .where(CalendarItemRow.owner_id == owner_id, CalendarItemRow.id == item_id)
                .values(**values, updated_at=func.now())
                .returning(CalendarItemRow)
            )
        if row is None:
            raise CalendarItemNotFoundError(str(item_id))
        return to_item(row)

    async def claim_due(self, limit: int, lease: timedelta) -> list[CalendarItem]:
        """Lease due items of known users. `SKIP LOCKED` keeps two dispatchers off the same row."""
        row = CalendarItemRow
        due = (
            select(row.id)
            .where(
                row.status == CalendarItemStatus.SCHEDULED.value,
                row.next_run_at <= func.now(),
                or_(row.lease_until.is_(None), row.lease_until < func.now()),
                exists().where(USERS.c.id == row.owner_id),
            )
            .order_by(row.next_run_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        async with self._sessionmaker() as session, session.begin():
            claimed = await session.scalars(
                update(row)
                .where(row.id.in_(due.scalar_subquery()))
                .values(lease_until=func.now() + lease)
                .returning(row)
            )
            return [to_item(item) for item in claimed]

    async def record_launch(
        self,
        item_id: UUID,
        run_id: UUID,
        launched_at: datetime,
        next_run_at: datetime | None,
        status: CalendarItemStatus,
    ) -> None:
        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                update(CalendarItemRow)
                .where(CalendarItemRow.id == item_id)
                .values(
                    last_run_id=run_id,
                    last_run_at=launched_at,
                    next_run_at=next_run_at,
                    status=status.value,
                    lease_until=None,
                    updated_at=func.now(),
                )
            )


def _owned(owner_id: UUID, item_id: UUID):
    return select(CalendarItemRow).where(
        CalendarItemRow.owner_id == owner_id, CalendarItemRow.id == item_id
    )


def to_item(row: CalendarItemRow) -> CalendarItem:
    amount = (
        {"amount": row.amount, "currency": row.currency}
        if row.amount is not None and row.currency
        else None
    )
    fields = {name: getattr(row, name) for name in CalendarItem.model_fields if name != "amount"}
    return CalendarItem.model_validate({**fields, "amount": amount}, strict=False)
