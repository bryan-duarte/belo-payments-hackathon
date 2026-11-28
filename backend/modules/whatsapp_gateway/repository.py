from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from modules.whatsapp_gateway.errors import WhatsAppPhoneTakenError
from modules.whatsapp_gateway.models import WhatsAppPhoneRow


class WhatsAppPhonesRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def register(self, owner_id: UUID, phone_e164: str) -> None:
        statement = (
            insert(WhatsAppPhoneRow)
            .values(owner_id=owner_id, phone_e164=phone_e164)
            .on_conflict_do_update(index_elements=["owner_id"], set_={"phone_e164": phone_e164})
        )
        try:
            async with self._sessionmaker() as session, session.begin():
                await session.execute(statement)
        except IntegrityError as error:
            raise WhatsAppPhoneTakenError(phone_e164) from error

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

    async def delete(self, owner_id: UUID) -> None:
        statement = delete(WhatsAppPhoneRow).where(WhatsAppPhoneRow.owner_id == owner_id)
        async with self._sessionmaker() as session, session.begin():
            await session.execute(statement)
