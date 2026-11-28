from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.onboarding import (
    MessageKind,
    MessageRole,
    OnboardingBank,
    OnboardingMessage,
    OnboardingSession,
    OnboardingStatus,
    OnboardingStep,
)
from modules.onboarding.models import OnboardingMessageRow, OnboardingSessionRow

TEXT_KEY = "text"
FORM_KEY = "form"
DATA_KEY = "data"


class OnboardingRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def create_session(self, owner_id: UUID) -> bool:
        """Insert the session once. False means the session already existed."""
        statement = (
            insert(OnboardingSessionRow)
            .values(
                owner_id=owner_id,
                step=OnboardingStep.WELCOME.value,
                status=OnboardingStatus.IN_PROGRESS.value,
                banks=[],
            )
            .on_conflict_do_nothing(index_elements=["owner_id"])
            .returning(OnboardingSessionRow.owner_id)
        )
        async with self._sessionmaker() as session, session.begin():
            return await session.scalar(statement) is not None

    async def get_session(self, owner_id: UUID) -> OnboardingSession | None:
        async with self._sessionmaker() as session:
            row = await session.get(OnboardingSessionRow, owner_id)
        return _to_session(row) if row is not None else None

    async def move(
        self,
        owner_id: UUID,
        step: OnboardingStep,
        banks: list[OnboardingBank] | None = None,
    ) -> None:
        values: dict[str, object] = {"step": step.value, "updated_at": func.now()}
        if banks is not None:
            values["banks"] = [bank.model_dump(mode="json") for bank in banks]
        if step is OnboardingStep.DONE:
            values["status"] = OnboardingStatus.COMPLETED.value
            values["completed_at"] = func.now()
        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                update(OnboardingSessionRow)
                .where(OnboardingSessionRow.owner_id == owner_id)
                .values(**values)
            )

    async def append_message(
        self,
        owner_id: UUID,
        role: MessageRole,
        kind: MessageKind,
        text: str | None = None,
        form: BaseModel | None = None,
        data: dict[str, object] | None = None,
    ) -> OnboardingMessage:
        payload: dict[str, object] = {TEXT_KEY: text, DATA_KEY: data}
        if form is not None:
            payload[FORM_KEY] = form.model_dump(mode="json")
        row = OnboardingMessageRow(
            owner_id=owner_id,
            role=role,
            kind=kind,
            payload=payload,
            form_id=uuid4() if form is not None else None,
            answered=False,
        )
        async with self._sessionmaker() as session, session.begin():
            session.add(row)
            await session.flush()
            await session.refresh(row)
        return _to_message(row)

    async def messages(self, owner_id: UUID, since_seq: int = 0) -> list[OnboardingMessage]:
        query = (
            select(OnboardingMessageRow)
            .where(OnboardingMessageRow.owner_id == owner_id, OnboardingMessageRow.seq > since_seq)
            .order_by(OnboardingMessageRow.seq)
        )
        async with self._sessionmaker() as session:
            return [_to_message(row) for row in await session.scalars(query)]

    async def form(self, owner_id: UUID, form_id: UUID) -> OnboardingMessage | None:
        query = select(OnboardingMessageRow).where(
            OnboardingMessageRow.owner_id == owner_id, OnboardingMessageRow.form_id == form_id
        )
        async with self._sessionmaker() as session:
            row = await session.scalar(query)
        return _to_message(row) if row is not None else None

    async def open_form(self, owner_id: UUID) -> OnboardingMessage | None:
        query = (
            select(OnboardingMessageRow)
            .where(_open_forms_of(owner_id))
            .order_by(OnboardingMessageRow.seq.desc())
            .limit(1)
        )
        async with self._sessionmaker() as session:
            row = await session.scalar(query)
        return _to_message(row) if row is not None else None

    async def mark_answered(self, owner_id: UUID, form_id: UUID) -> bool:
        """Close an open form. False means it was answered before: the second answer loses."""
        statement = (
            update(OnboardingMessageRow)
            .where(
                OnboardingMessageRow.owner_id == owner_id,
                OnboardingMessageRow.form_id == form_id,
                OnboardingMessageRow.answered.is_(False),
            )
            .values(answered=True)
            .returning(OnboardingMessageRow.seq)
        )
        async with self._sessionmaker() as session, session.begin():
            return await session.scalar(statement) is not None

    async def stalled_owners(self) -> list[UUID]:
        """Sessions in progress with no open form. After a restart, nothing works on them."""
        session_row = OnboardingSessionRow
        query = select(session_row.owner_id).where(
            session_row.status == OnboardingStatus.IN_PROGRESS.value,
            ~exists().where(_open_forms_of(session_row.owner_id)),
        )
        async with self._sessionmaker() as session:
            return list(await session.scalars(query))


def _open_forms_of(owner_id):
    return (
        (OnboardingMessageRow.owner_id == owner_id)
        & OnboardingMessageRow.form_id.is_not(None)
        & OnboardingMessageRow.answered.is_(False)
    )


def _to_session(row: OnboardingSessionRow) -> OnboardingSession:
    return OnboardingSession(
        owner_id=row.owner_id,
        step=OnboardingStep(row.step),
        status=OnboardingStatus(row.status),
        banks=[OnboardingBank.model_validate(bank) for bank in row.banks],
        started_at=row.started_at,
        completed_at=row.completed_at,
    )


def _to_message(row: OnboardingMessageRow) -> OnboardingMessage:
    return OnboardingMessage.model_validate(
        {
            "seq": row.seq,
            "role": row.role,
            "kind": row.kind,
            "text": row.payload.get(TEXT_KEY),
            "form_id": row.form_id,
            "form": row.payload.get(FORM_KEY),
            "answered": row.answered,
            "data": row.payload.get(DATA_KEY),
            "created_at": row.created_at,
        }
    )
