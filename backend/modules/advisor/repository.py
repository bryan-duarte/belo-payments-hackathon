from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.advisor import ScanTrigger, Suggestion, SuggestionDraft, SuggestionStatus
from modules.advisor.models import SuggestionRow

SCHEDULED_SCAN_LOCK_KEY = 61_000_061


class SuggestionsRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def insert_new(
        self, owner_id: UUID, drafts: list[SuggestionDraft], trigger: ScanTrigger
    ) -> list[Suggestion]:
        """Stores drafts whose fingerprint is new for this owner and returns only those."""
        if not drafts:
            return []
        values = [_to_values(owner_id, draft, trigger) for draft in drafts]
        statement = (
            insert(SuggestionRow)
            .values(values)
            .on_conflict_do_nothing(index_elements=["owner_id", "fingerprint"])
            .returning(SuggestionRow)
        )
        async with self._sessionmaker() as session, session.begin():
            rows = (await session.scalars(statement)).all()
        position = {draft.fingerprint: index for index, draft in enumerate(drafts)}
        created = sorted(rows, key=lambda row: position[row.fingerprint])
        return [_to_suggestion(row) for row in created]

    async def list(self, owner_id: UUID, status: SuggestionStatus | None) -> list[Suggestion]:
        query = select(SuggestionRow).where(SuggestionRow.owner_id == owner_id)
        if status is not None:
            query = query.where(SuggestionRow.status == status.value)
        query = query.order_by(SuggestionRow.created_at.desc(), SuggestionRow.id)
        async with self._sessionmaker() as session:
            rows = (await session.scalars(query)).all()
        return [_to_suggestion(row) for row in rows]

    async def get(self, owner_id: UUID, suggestion_id: UUID) -> Suggestion | None:
        query = select(SuggestionRow).where(
            SuggestionRow.owner_id == owner_id, SuggestionRow.id == suggestion_id
        )
        async with self._sessionmaker() as session:
            row = await session.scalar(query)
        return _to_suggestion(row) if row is not None else None

    async def transition(
        self,
        owner_id: UUID,
        suggestion_id: UUID,
        expected: SuggestionStatus,
        target: SuggestionStatus,
        run_id: UUID | None = None,
    ) -> Suggestion | None:
        """Compare-and-set on status. Returns None when the row was not in `expected`."""
        resolved_at = None if target is SuggestionStatus.OPEN else datetime.now(UTC)
        statement = (
            update(SuggestionRow)
            .where(
                SuggestionRow.owner_id == owner_id,
                SuggestionRow.id == suggestion_id,
                SuggestionRow.status == expected.value,
            )
            .values(status=target.value, resolved_at=resolved_at, run_id=run_id)
            .returning(SuggestionRow)
        )
        async with self._sessionmaker() as session, session.begin():
            row = await session.scalar(statement)
        return _to_suggestion(row) if row is not None else None

    @asynccontextmanager
    async def scheduled_scan_lock(self) -> AsyncIterator[bool]:
        """A Postgres advisory lock so only one replica runs the scheduled scan."""
        async with self._sessionmaker() as session:
            acquired = bool(
                await session.scalar(
                    text("SELECT pg_try_advisory_lock(:key)"), {"key": SCHEDULED_SCAN_LOCK_KEY}
                )
            )
            try:
                yield acquired
            finally:
                if acquired:
                    await session.execute(
                        text("SELECT pg_advisory_unlock(:key)"), {"key": SCHEDULED_SCAN_LOCK_KEY}
                    )
                    await session.commit()


def _to_values(owner_id: UUID, draft: SuggestionDraft, trigger: ScanTrigger) -> dict[str, object]:
    return {
        "owner_id": owner_id,
        "kind": draft.kind.value,
        "severity": draft.severity.value,
        "status": SuggestionStatus.OPEN.value,
        "fingerprint": draft.fingerprint,
        "title": draft.title,
        "insight": draft.insight,
        "action": draft.action.model_dump(mode="json", exclude_none=True),
        "evidence": list(draft.evidence),
        "trigger": trigger.value,
    }


def _to_suggestion(row: SuggestionRow) -> Suggestion:
    return Suggestion.model_validate(
        {
            "id": row.id,
            "kind": row.kind,
            "severity": row.severity,
            "status": row.status,
            "title": row.title,
            "insight": row.insight,
            "action": row.action,
            "evidence": row.evidence,
            "trigger": row.trigger,
            "run_id": row.run_id,
            "created_at": row.created_at,
            "resolved_at": row.resolved_at,
        }
    )
