from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.bill_intake import InboundMessage, MessageKind, MessageSource, MessageStatus
from modules.bill_intake.models import TEXT_MAX_CHARS, InboundMessageRow


@dataclass(frozen=True)
class StoredInboundMessage:
    id: UUID
    owner_id: UUID
    source: MessageSource
    sender: str
    subject: str
    received_at: datetime
    kind: MessageKind | None
    status: MessageStatus
    result_ref: str | None
    error: str | None


class InboundMessagesRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def insert_once(self, message: InboundMessage) -> bool:
        """False when the same delivery arrived before: the provider retried it."""
        statement = (
            insert(InboundMessageRow)
            .values(
                id=message.id,
                owner_id=message.owner_id,
                source=message.source.value,
                external_id=message.external_id[:TEXT_MAX_CHARS],
                sender=message.sender[:TEXT_MAX_CHARS],
                subject=message.subject[:TEXT_MAX_CHARS],
                received_at=message.received_at,
                status=MessageStatus.RECEIVED.value,
            )
            .on_conflict_do_nothing(index_elements=["source", "external_id"])
            .returning(InboundMessageRow.id)
        )
        async with self._sessionmaker() as session, session.begin():
            return await session.scalar(statement) is not None

    async def mark(
        self,
        message_id: UUID,
        status: MessageStatus,
        result_ref: str | None = None,
        error: str | None = None,
    ) -> None:
        values: dict[str, object] = {"status": status.value, "error": error}
        if result_ref is not None:
            values["result_ref"] = result_ref
        statement = (
            update(InboundMessageRow).where(InboundMessageRow.id == message_id).values(**values)
        )
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)

    async def set_kind(self, message_id: UUID, kind: MessageKind, confidence: float | None) -> None:
        statement = (
            update(InboundMessageRow)
            .where(InboundMessageRow.id == message_id)
            .values(kind=kind.value, kind_confidence=confidence)
        )
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)

    async def list_for(
        self, owner_id: UUID, status: MessageStatus | None = None
    ) -> list[StoredInboundMessage]:
        statement = select(InboundMessageRow).where(InboundMessageRow.owner_id == owner_id)
        if status is not None:
            statement = statement.where(InboundMessageRow.status == status.value)
        statement = statement.order_by(InboundMessageRow.received_at.desc())
        async with self._sessionmaker() as session:
            return [_stored(row) for row in await session.scalars(statement)]


def _stored(row: InboundMessageRow) -> StoredInboundMessage:
    return StoredInboundMessage(
        id=row.id,
        owner_id=row.owner_id,
        source=MessageSource(row.source),
        sender=row.sender,
        subject=row.subject,
        received_at=row.received_at,
        kind=MessageKind(row.kind) if row.kind is not None else None,
        status=MessageStatus(row.status),
        result_ref=row.result_ref,
        error=row.error,
    )
