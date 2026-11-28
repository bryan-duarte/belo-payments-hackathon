import re
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.memory import MemoryCreate, MemoryDraft, MemoryRecord, MemorySource, MemoryUpdate
from modules.memory.errors import MemoryNotFoundError
from modules.memory.models import MemoryRow

WHITESPACE = re.compile(r"\s+")


def normalized_text(text: str) -> str:
    return WHITESPACE.sub(" ", text).strip().casefold()


class MemoryRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def list_for_owner(self, owner_id: UUID, active_only: bool = False) -> list[MemoryRecord]:
        query = select(MemoryRow).where(MemoryRow.owner_id == owner_id)
        if active_only:
            query = query.where(MemoryRow.active)
        query = query.order_by(MemoryRow.updated_at.desc())
        async with self._sessionmaker() as session:
            rows = await session.scalars(query)
            return [_to_record(row) for row in rows]

    async def create(
        self,
        owner_id: UUID,
        memory: MemoryCreate,
        source: MemorySource,
        source_id: UUID | None = None,
    ) -> MemoryRecord:
        row = MemoryRow(
            owner_id=owner_id,
            kind=memory.kind.value,
            text=memory.text.strip(),
            counterparty=_clean_counterparty(memory.counterparty),
            source=source.value,
            source_id=source_id,
            active=True,
        )
        async with self._sessionmaker() as session, session.begin():
            session.add(row)
            await session.flush()
            await session.refresh(row)
        return _to_record(row)

    async def update(self, owner_id: UUID, memory_id: UUID, update: MemoryUpdate) -> MemoryRecord:
        changes = update.model_dump(exclude_unset=True)
        async with self._sessionmaker() as session, session.begin():
            row = await session.scalar(_owned(owner_id, memory_id).with_for_update())
            if row is None:
                raise MemoryNotFoundError(str(memory_id))
            if "kind" in changes and update.kind is not None:
                row.kind = update.kind.value
            if "text" in changes and update.text is not None:
                row.text = update.text.strip()
            if "counterparty" in changes:
                row.counterparty = _clean_counterparty(update.counterparty)
            if "active" in changes and update.active is not None:
                row.active = update.active
            await session.flush()
            await session.refresh(row)
        return _to_record(row)

    async def delete(self, owner_id: UUID, memory_id: UUID) -> None:
        async with self._sessionmaker() as session, session.begin():
            deleted_id = await session.scalar(
                delete(MemoryRow)
                .where(MemoryRow.owner_id == owner_id, MemoryRow.id == memory_id)
                .returning(MemoryRow.id)
            )
        if deleted_id is None:
            raise MemoryNotFoundError(str(memory_id))

    async def upsert_by_source(
        self, owner_id: UUID, source: MemorySource, source_id: UUID, draft: MemoryDraft
    ) -> MemoryRecord:
        """One memory per source row. An update keeps `active`, so a user's choice stays."""
        async with self._sessionmaker() as session, session.begin():
            row = await session.scalar(
                select(MemoryRow)
                .where(
                    MemoryRow.owner_id == owner_id,
                    MemoryRow.source == source.value,
                    MemoryRow.source_id == source_id,
                )
                .with_for_update()
            )
            if row is None:
                row = MemoryRow(owner_id=owner_id, source=source.value, source_id=source_id)
                session.add(row)
            row.kind = draft.kind.value
            row.text = draft.text.strip()
            row.counterparty = _clean_counterparty(draft.counterparty)
            await session.flush()
            await session.refresh(row)
        return _to_record(row)

    async def deactivate_by_source(
        self, owner_id: UUID, source: MemorySource, source_id: UUID
    ) -> None:
        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                update(MemoryRow)
                .where(
                    MemoryRow.owner_id == owner_id,
                    MemoryRow.source == source.value,
                    MemoryRow.source_id == source_id,
                )
                .values(active=False)
            )

    async def active_texts(self, owner_id: UUID) -> set[str]:
        async with self._sessionmaker() as session:
            texts = await session.scalars(
                select(MemoryRow.text).where(MemoryRow.owner_id == owner_id, MemoryRow.active)
            )
            return {normalized_text(text) for text in texts}


def _owned(owner_id: UUID, memory_id: UUID):
    return select(MemoryRow).where(MemoryRow.owner_id == owner_id, MemoryRow.id == memory_id)


def _clean_counterparty(counterparty: str | None) -> str | None:
    if counterparty is None:
        return None
    return counterparty.strip() or None


def _to_record(row: MemoryRow) -> MemoryRecord:
    return MemoryRecord.model_validate(
        {
            "id": row.id,
            "kind": row.kind,
            "text": row.text,
            "counterparty": row.counterparty,
            "source": row.source,
            "source_id": row.source_id,
            "active": row.active,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
    )
