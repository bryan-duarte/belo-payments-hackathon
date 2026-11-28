import asyncio
from decimal import Decimal
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.money import Currency
from core.config import Settings
from core.db import build_pools
from core.logging_config import configure_logging, get_logger
from modules.belo_gateway.models import SimAccountRow, SimCardRow
from scripts.seed_demo_user import ensure_demo_user

logger = get_logger(__name__)

DEMO_ACCOUNT_BALANCES: dict[Currency, Decimal] = {
    Currency.ARS: Decimal("250000"),
    Currency.USD: Decimal("300"),
    Currency.USDC: Decimal("150"),
}
DEMO_CARD = {"card_id": "card-1", "label": "Belo Visa", "last4": "4242"}


def demo_account_id(currency: Currency) -> str:
    return f"{currency.value.lower()}-main"


async def seed_bank_for(owner_id: UUID, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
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
