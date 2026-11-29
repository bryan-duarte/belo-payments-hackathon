from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.whatsapp import (
    KapsoSandboxSession,
    WhatsAppBusinessSetup,
    WhatsAppConnectionMode,
    WhatsAppLinkStatus,
    WhatsAppPhoneRecord,
)
from modules.whatsapp_gateway.errors import WhatsAppPhoneTakenError
from modules.whatsapp_gateway.models import WhatsAppBusinessSetupRow, WhatsAppPhoneRow

CLEARED_ACTIVATION = {
    "kapso_session_id": None,
    "activation_code": None,
    "activation_link": None,
    "activation_expires_at": None,
    "activated_at": None,
    "phone_number_id": None,
    "webhook_id": None,
}


class WhatsAppPhonesRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def register(self, owner_id: UUID, phone_e164: str) -> None:
        """Save the phone as pending; a new phone always needs a new activation."""
        pending = {
            "phone_e164": phone_e164,
            "status": WhatsAppLinkStatus.PENDING.value,
            "mode": WhatsAppConnectionMode.SANDBOX.value,
        }
        statement = (
            insert(WhatsAppPhoneRow)
            .values(owner_id=owner_id, **pending, **CLEARED_ACTIVATION)
            .on_conflict_do_update(
                index_elements=["owner_id"], set_={**pending, **CLEARED_ACTIVATION}
            )
        )
        try:
            async with self._sessionmaker() as session, session.begin():
                await session.execute(statement)
        except IntegrityError as error:
            raise WhatsAppPhoneTakenError(phone_e164) from error

    async def get(self, owner_id: UUID) -> WhatsAppPhoneRecord | None:
        async with self._sessionmaker() as session:
            row = await session.get(WhatsAppPhoneRow, owner_id)
            return _to_record(row) if row is not None else None

    async def phone_of(self, owner_id: UUID) -> str | None:
        statement = select(WhatsAppPhoneRow.phone_e164).where(WhatsAppPhoneRow.owner_id == owner_id)
        async with self._sessionmaker() as session:
            return await session.scalar(statement)

    async def owner_of(self, phone_e164: str) -> UUID | None:
        statement = select(WhatsAppPhoneRow.owner_id).where(
            WhatsAppPhoneRow.phone_e164 == phone_e164
        )
        async with self._sessionmaker() as session:
            return await session.scalar(statement)

    async def owner_of_number(self, phone_number_id: str) -> UUID | None:
        statement = select(WhatsAppPhoneRow.owner_id).where(
            WhatsAppPhoneRow.phone_number_id == phone_number_id,
            WhatsAppPhoneRow.status == WhatsAppLinkStatus.ACTIVE.value,
        )
        async with self._sessionmaker() as session:
            return await session.scalar(statement)

    async def activate_business_number(
        self, owner_id: UUID, phone_e164: str, phone_number_id: str, webhook_id: str | None
    ) -> None:
        """Link an own WhatsApp Business number; it replaces any sandbox phone of the owner."""
        values = {
            **CLEARED_ACTIVATION,
            "phone_e164": phone_e164,
            "status": WhatsAppLinkStatus.ACTIVE.value,
            "mode": WhatsAppConnectionMode.OWN_NUMBER.value,
            "phone_number_id": phone_number_id,
            "webhook_id": webhook_id,
            "activated_at": datetime.now(UTC),
        }
        statement = (
            insert(WhatsAppPhoneRow)
            .values(owner_id=owner_id, **values)
            .on_conflict_do_update(index_elements=["owner_id"], set_=values)
        )
        try:
            async with self._sessionmaker() as session, session.begin():
                await session.execute(statement)
        except IntegrityError as error:
            raise WhatsAppPhoneTakenError(phone_e164) from error

    async def business_setup(self, owner_id: UUID) -> WhatsAppBusinessSetup | None:
        async with self._sessionmaker() as session:
            row = await session.get(WhatsAppBusinessSetupRow, owner_id)
        if row is None:
            return None
        return WhatsAppBusinessSetup(
            kapso_customer_id=row.kapso_customer_id, setup_link_id=row.setup_link_id
        )

    async def save_business_setup(
        self, owner_id: UUID, kapso_customer_id: str, setup_link_id: str | None
    ) -> None:
        values = {"kapso_customer_id": kapso_customer_id, "setup_link_id": setup_link_id}
        statement = (
            insert(WhatsAppBusinessSetupRow)
            .values(owner_id=owner_id, **values)
            .on_conflict_do_update(index_elements=["owner_id"], set_=values)
        )
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)

    async def save_session(self, owner_id: UUID, sandbox: KapsoSandboxSession) -> None:
        await self._update(
            owner_id,
            kapso_session_id=sandbox.session_id,
            activation_code=sandbox.activation_code,
            activation_link=sandbox.activation_link,
            activation_expires_at=sandbox.expires_at,
        )

    async def mark_active(self, owner_id: UUID, activated_at: datetime | None = None) -> None:
        await self._update(
            owner_id,
            status=WhatsAppLinkStatus.ACTIVE.value,
            activation_code=None,
            activation_link=None,
            activation_expires_at=None,
            activated_at=activated_at or datetime.now(UTC),
        )

    async def delete(self, owner_id: UUID) -> None:
        statement = delete(WhatsAppPhoneRow).where(WhatsAppPhoneRow.owner_id == owner_id)
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)

    async def _update(self, owner_id: UUID, **values: object) -> None:
        statement = (
            update(WhatsAppPhoneRow).where(WhatsAppPhoneRow.owner_id == owner_id).values(**values)
        )
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)


def _to_record(row: WhatsAppPhoneRow) -> WhatsAppPhoneRecord:
    return WhatsAppPhoneRecord(
        owner_id=str(row.owner_id),
        phone_e164=row.phone_e164,
        status=WhatsAppLinkStatus(row.status),
        kapso_session_id=row.kapso_session_id,
        activation_code=row.activation_code,
        activation_link=row.activation_link,
        activation_expires_at=row.activation_expires_at,
        activated_at=row.activated_at,
        mode=WhatsAppConnectionMode(row.mode),
        phone_number_id=row.phone_number_id,
    )
