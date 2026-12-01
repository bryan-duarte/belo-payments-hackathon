import asyncio
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.money import Currency
from core.config import Settings
from core.db import build_pools
from core.logging_config import configure_logging, get_logger
from modules.belo_gateway.models import SimAccountRow, SimCardRow, SimTransferRow
from scripts.demo_history import (
    DEMO_HISTORY,
    PERSONA_HISTORY,
    PlannedTransaction,
    history_for,
)
from scripts.seed_demo_user import ensure_demo_user

logger = get_logger(__name__)

DEMO_ACCOUNT_BALANCES: dict[Currency, Decimal] = {
    Currency.CLP: Decimal("1200000"),
    Currency.USD: Decimal("300"),
    Currency.USDC: Decimal("150"),
}
DEMO_CARD = {"card_id": "card-1", "label": "Belo Visa", "last4": "4242"}


def demo_account_id(currency: Currency) -> str:
    return f"{currency.value.lower()}-main"


async def seed_bank_for(
    owner_id: UUID,
    sessionmaker: async_sessionmaker[AsyncSession],
    plan: tuple[PlannedTransaction, ...] = DEMO_HISTORY,
) -> None:
    account_rows = [
        {
            "owner_id": owner_id,
            "account_id": demo_account_id(currency),
            "currency": currency.value,
            "balance": balance,
        }
        for currency, balance in DEMO_ACCOUNT_BALANCES.items()
    ]
    async with sessionmaker() as session, session.begin():
        await session.execute(insert(SimAccountRow).values(account_rows).on_conflict_do_nothing())
        await session.execute(
            insert(SimCardRow).values(owner_id=owner_id, **DEMO_CARD).on_conflict_do_nothing()
        )
        await _seed_history(session, owner_id, plan)


async def seed_persona_bank_for(
    owner_id: UUID, sessionmaker: async_sessionmaker[AsyncSession]
) -> None:
    """The Belo account of a demo-mode account, consistent with the persona's statements."""
    await seed_bank_for(owner_id, sessionmaker, PERSONA_HISTORY)


async def _seed_history(
    session: AsyncSession, owner_id: UUID, plan: tuple[PlannedTransaction, ...]
) -> None:
    accounts = (
        await session.scalars(select(SimAccountRow).where(SimAccountRow.owner_id == owner_id))
    ).all()
    account_ids = {
        Currency(account.currency): account.id
        for account in accounts
        if account.account_id == demo_account_id(Currency(account.currency))
    }
    closing = {currency: DEMO_ACCOUNT_BALANCES[currency] for currency in account_ids}
    rows = [
        {
            "owner_id": owner_id,
            "sim_account_id": account_ids[seeded.currency],
            "counterparty": seeded.counterparty,
            "amount": seeded.amount,
            "currency": seeded.currency.value,
            "direction": seeded.direction.value,
            "category": seeded.category,
            "balance_after": seeded.balance_after,
            "reference": seeded.reference,
            "created_at": seeded.executed_at,
        }
        for seeded in history_for(owner_id, closing, plan=plan)
    ]
    if rows:
        await session.execute(insert(SimTransferRow).values(rows).on_conflict_do_nothing())


async def seed_demo_bank(settings: Settings) -> None:
    pools = build_pools(settings.db)
    try:
        demo_user = await ensure_demo_user(settings, pools.product.sessionmaker)
        await seed_bank_for(demo_user.user_id, pools.product.sessionmaker)
        logger.info("demo_bank_ready", user_id=str(demo_user.user_id))
    finally:
        await pools.dispose()


if __name__ == "__main__":
    settings = Settings()
    configure_logging(settings.log_format)
    asyncio.run(seed_demo_bank(settings))
