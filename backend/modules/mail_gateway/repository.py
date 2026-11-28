from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.gmail import GmailConnectionStatus
from modules.mail_gateway.models import GmailConnectionRow


@dataclass(frozen=True)
class StoredGmailConnection:
    owner_id: UUID
    connected_account_id: str
    status: GmailConnectionStatus
    trigger_id: str | None
    email_address: str | None
    connected_at: datetime | None
    updated_at: datetime


class GmailConnectionsRepository:
    """One Composio Gmail connection per user."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def upsert_initiated(self, owner_id: UUID, connected_account_id: str) -> None:
        values = {
            "connected_account_id": connected_account_id,
            "status": GmailConnectionStatus.INITIATED.value,
            "trigger_id": None,
            "email_address": None,
            "connected_at": None,
            "updated_at": datetime.now(UTC),
        }
        statement = insert(GmailConnectionRow).values(owner_id=owner_id, **values)
        statement = statement.on_conflict_do_update(index_elements=["owner_id"], set_=values)
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()

    async def mark_status(
        self, owner_id: UUID, status: GmailConnectionStatus, email_address: str | None = None
    ) -> None:
        values: dict[str, object] = {"status": status.value}
        if status == GmailConnectionStatus.ACTIVE:
            values["connected_at"] = datetime.now(UTC)
            values["email_address"] = email_address
        await self._update(owner_id, values)

    async def set_trigger(self, owner_id: UUID, trigger_id: str) -> None:
        await self._update(owner_id, {"trigger_id": trigger_id})

    async def by_owner(self, owner_id: UUID) -> StoredGmailConnection | None:
        async with self._sessionmaker() as session:
            row = await session.get(GmailConnectionRow, owner_id)
            return _stored(row) if row is not None else None

    async def by_account(self, connected_account_id: str) -> StoredGmailConnection | None:
        statement = select(GmailConnectionRow).where(
            GmailConnectionRow.connected_account_id == connected_account_id
        )
        async with self._sessionmaker() as session:
            row = (await session.execute(statement)).scalar_one_or_none()
            return _stored(row) if row is not None else None

    async def delete(self, owner_id: UUID) -> None:
        async with self._sessionmaker() as session:
            await session.execute(
                delete(GmailConnectionRow).where(GmailConnectionRow.owner_id == owner_id)
            )
            await session.commit()

    async def _update(self, owner_id: UUID, values: dict[str, object]) -> None:
        statement = (
            update(GmailConnectionRow)
            .where(GmailConnectionRow.owner_id == owner_id)
            .values(**values, updated_at=datetime.now(UTC))
        )
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()


def _stored(row: GmailConnectionRow) -> StoredGmailConnection:
    return StoredGmailConnection(
        owner_id=row.owner_id,
        connected_account_id=row.connected_account_id,
        status=GmailConnectionStatus(row.status),
        trigger_id=row.trigger_id,
        email_address=row.email_address,
        connected_at=row.connected_at,
        updated_at=row.updated_at,
    )
