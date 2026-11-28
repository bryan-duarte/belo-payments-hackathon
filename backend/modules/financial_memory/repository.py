from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.financial_memory import (
    EventDraft,
    FactDraft,
    FinancialEvent,
    FinancialFact,
    MerchantProfile,
)
from modules.financial_memory.models import FinancialEventRow, FinancialFactRow, MerchantProfileRow


class FinancialMemoryRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def facts(self, owner_id: UUID) -> list[FinancialFact]:
        query = (
            select(FinancialFactRow)
            .where(FinancialFactRow.owner_id == owner_id)
            .order_by(FinancialFactRow.fact_key)
        )
        async with self._sessionmaker() as session:
            return [_fact(row) for row in await session.scalars(query)]

    async def upsert_facts(self, owner_id: UUID, drafts: list[FactDraft]) -> list[FinancialFact]:
        """Insert at version 1. A conflict on `fact_key` replaces the row and adds 1."""
        stored: list[FinancialFact] = []
        async with self._sessionmaker() as session, session.begin():
            for draft in drafts:
                values = {"owner_id": owner_id, **draft.model_dump(mode="json")}
                statement = insert(FinancialFactRow).values(**values, version=1)
                statement = statement.on_conflict_do_update(
                    index_elements=["owner_id", "fact_key"],
                    set_={
                        **{key: statement.excluded[key] for key in FactDraft.model_fields},
                        "version": FinancialFactRow.version + 1,
                        "updated_at": func.now(),
                    },
                ).returning(FinancialFactRow)
                row = await session.scalar(statement)
                stored.append(_fact(row))
        return stored

    async def events(self, owner_id: UUID, limit: int | None = None) -> list[FinancialEvent]:
        query = (
            select(FinancialEventRow)
            .where(FinancialEventRow.owner_id == owner_id)
            .order_by(FinancialEventRow.occurred_at.desc(), FinancialEventRow.dedup_key)
            .limit(limit)
        )
        async with self._sessionmaker() as session:
            return [_event(row) for row in await session.scalars(query)]

    async def insert_events(self, owner_id: UUID, drafts: list[EventDraft]) -> int:
        """Skip a draft whose `dedup_key` exists. Return how many rows are new."""
        inserted = 0
        async with self._sessionmaker() as session, session.begin():
            for draft in drafts:
                new_id = await session.scalar(
                    insert(FinancialEventRow)
                    .values(owner_id=owner_id, **draft.model_dump(mode="json"))
                    .on_conflict_do_nothing(index_elements=["owner_id", "dedup_key"])
                    .returning(FinancialEventRow.id)
                )
                inserted += new_id is not None
        return inserted

    async def merchant_profiles(
        self, owner_id: UUID, keys: list[str]
    ) -> dict[str, MerchantProfile]:
        if not keys:
            return {}
        query = select(MerchantProfileRow).where(
            MerchantProfileRow.owner_id == owner_id, MerchantProfileRow.merchant_key.in_(keys)
        )
        async with self._sessionmaker() as session:
            return {row.merchant_key: _profile(row) for row in await session.scalars(query)}

    async def save_merchant_profiles(self, owner_id: UUID, profiles: list[MerchantProfile]) -> None:
        """Never cache a person: a name is not a fact about the world."""
        cacheable = [profile for profile in profiles if not profile.is_person]
        if not cacheable:
            return
        rows = [
            {"owner_id": owner_id, **profile.model_dump(mode="json", exclude={"is_person"})}
            for profile in cacheable
        ]
        async with self._sessionmaker() as session, session.begin():
            await session.execute(insert(MerchantProfileRow).values(rows).on_conflict_do_nothing())


def _fact(row: FinancialFactRow) -> FinancialFact:
    return FinancialFact.model_validate(row, from_attributes=True)


def _event(row: FinancialEventRow) -> FinancialEvent:
    return FinancialEvent.model_validate(row, from_attributes=True)


def _profile(row: MerchantProfileRow) -> MerchantProfile:
    return MerchantProfile.model_validate(
        {
            "merchant_key": row.merchant_key,
            "commitment_kind": row.commitment_kind,
            "spend_category": row.spend_category,
            "is_merchant_spend": row.is_merchant_spend,
            "is_own_transfer": row.is_own_transfer,
            "is_online": row.is_online,
            "discount_worthy": row.discount_worthy,
            "life_domains": tuple(row.life_domains),
            "brand_display": row.brand_display,
        },
        strict=False,
    )
