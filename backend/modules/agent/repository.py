from typing import NamedTuple
from uuid import UUID

from sqlalchemy import Integer, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.agent import RunEvent, RunEventType, RunPurpose, RunStatus, RunView
from modules.agent.errors import RunNotFoundError
from modules.agent.models import AgentRunEventRow, AgentRunRow

UNFINISHED_STATUSES = (RunStatus.QUEUED.value, RunStatus.RUNNING.value)

# Offers a run recorded with record_findings, read from its events. NULL when it recorded none.
OFFERS_FOUND = (
    select(
        func.sum(func.jsonb_array_length(AgentRunEventRow.payload["offers"]).cast(Integer)).cast(
            Integer
        )
    )
    .where(
        AgentRunEventRow.run_id == AgentRunRow.id,
        AgentRunEventRow.type == RunEventType.FINDINGS_RECORDED.value,
    )
    .correlate(AgentRunRow)
    .scalar_subquery()
    .label("offers_found")
)


class SweptRun(NamedTuple):
    id: UUID
    owner_id: UUID
    calendar_item_id: UUID | None


class AgentRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def create_run(
        self,
        owner_id: UUID,
        instruction: str,
        purpose: RunPurpose = RunPurpose.CHAT,
        calendar_item_id: UUID | None = None,
        title: str | None = None,
    ) -> RunView:
        row = AgentRunRow(
            owner_id=owner_id,
            instruction=instruction,
            status=RunStatus.QUEUED,
            purpose=purpose.value,
            calendar_item_id=calendar_item_id,
            title=title,
        )
        async with self._sessionmaker() as session, session.begin():
            session.add(row)
            await session.flush()
            await session.refresh(row)
        return _to_view(row)

    async def mark_running(self, run_id: UUID) -> None:
        await self._update_run(run_id, status=RunStatus.RUNNING.value)

    async def finish_run(
        self,
        run_id: UUID,
        status: RunStatus,
        summary: str,
        limit_hit: str | None,
        operation_id: UUID | None,
    ) -> None:
        await self._update_run(
            run_id,
            status=status.value,
            summary=summary,
            limit_hit=limit_hit,
            operation_id=operation_id,
        )

    async def get_run(self, owner_id: UUID, run_id: UUID) -> RunView:
        statement = select(AgentRunRow, OFFERS_FOUND).where(
            AgentRunRow.id == run_id, AgentRunRow.owner_id == owner_id
        )
        async with self._sessionmaker() as session:
            found = (await session.execute(statement)).first()
        if found is None:
            raise RunNotFoundError(str(run_id))
        return _to_view(*found)

    async def list_runs(self, owner_id: UUID, limit: int) -> list[RunView]:
        statement = (
            select(AgentRunRow, OFFERS_FOUND)
            .where(AgentRunRow.owner_id == owner_id)
            .order_by(AgentRunRow.created_at.desc())
            .limit(limit)
        )
        async with self._sessionmaker() as session:
            rows = (await session.execute(statement)).all()
        return [_to_view(row, offers_found) for row, offers_found in rows]

    async def list_runs_for_items(self, owner_id: UUID, item_ids: list[UUID]) -> list[RunView]:
        if not item_ids:
            return []
        statement = (
            select(AgentRunRow)
            .where(AgentRunRow.owner_id == owner_id, AgentRunRow.calendar_item_id.in_(item_ids))
            .order_by(AgentRunRow.created_at)
        )
        async with self._sessionmaker() as session:
            rows = (await session.scalars(statement)).all()
        return [_to_view(row) for row in rows]

    async def insert_event(
        self, run_id: UUID, event_type: RunEventType, payload: dict[str, object]
    ) -> RunEvent:
        row = AgentRunEventRow(run_id=run_id, type=event_type.value, payload=payload)
        async with self._sessionmaker() as session, session.begin():
            session.add(row)
            await session.flush()
            await session.refresh(row)
        return _to_event(row)

    async def list_events(self, run_id: UUID) -> list[RunEvent]:
        statement = (
            select(AgentRunEventRow)
            .where(AgentRunEventRow.run_id == run_id)
            .order_by(AgentRunEventRow.seq)
        )
        async with self._sessionmaker() as session:
            rows = (await session.scalars(statement)).all()
        return [_to_event(row) for row in rows]

    async def fail_unfinished_runs(self, summary: str) -> list[SweptRun]:
        statement = (
            update(AgentRunRow)
            .where(AgentRunRow.status.in_(UNFINISHED_STATUSES))
            .values(status=RunStatus.FAILED.value, summary=summary, updated_at=func.now())
            .returning(AgentRunRow.id, AgentRunRow.owner_id, AgentRunRow.calendar_item_id)
        )
        async with self._sessionmaker() as session, session.begin():
            swept_runs = [SweptRun(*row) for row in (await session.execute(statement)).all()]
            session.add_all(
                AgentRunEventRow(
                    run_id=swept_run.id,
                    type=RunEventType.RUN_FINISHED.value,
                    payload={"status": RunStatus.FAILED.value, "summary": summary},
                )
                for swept_run in swept_runs
            )
        return swept_runs

    async def _update_run(self, run_id: UUID, **values: object) -> None:
        statement = (
            update(AgentRunRow)
            .where(AgentRunRow.id == run_id)
            .values(**values, updated_at=func.now())
        )
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)


def _to_view(row: AgentRunRow, offers_found: int | None = None) -> RunView:
    return RunView.model_validate(
        {
            "id": row.id,
            "instruction": row.instruction,
            "status": row.status,
            "summary": row.summary,
            "limit_hit": row.limit_hit,
            "operation_id": row.operation_id,
            "created_at": row.created_at,
            "purpose": row.purpose,
            "calendar_item_id": row.calendar_item_id,
            "title": row.title,
            "offers_found": offers_found,
        }
    )


def _to_event(row: AgentRunEventRow) -> RunEvent:
    return RunEvent.model_validate(
        {
            "seq": row.seq,
            "run_id": row.run_id,
            "type": row.type,
            "payload": row.payload,
            "at": row.created_at,
        }
    )
