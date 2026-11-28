import asyncio
from decimal import Decimal
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.money import Currency
from core.config import Settings
from core.db import build_pools
from core.logging_config import configure_logging, get_logger
from modules.auth import AuthService, UsersRepository
from modules.belo_gateway.models import SimAccountRow, SimCardRow
from scripts.seed_demo_user import DemoPasswordMissingError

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
    if settings.demo.user_password is None:
        raise DemoPasswordMissingError("set BELO_DEMO__USER_PASSWORD to seed the demo bank")
    pools = build_pools(settings.db)
    try:
        auth_service = AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt)
        demo_user = await auth_service.ensure_user_with_password(
            settings.demo.user_email, settings.demo.user_password.get_secret_value()
        )
        await seed_bank_for(demo_user.user_id, pools.product.sessionmaker)
        logger.info("demo_bank_ready", user_id=str(demo_user.user_id))
    finally:
        await pools.dispose()


if __name__ == "__main__":
    settings = Settings()
    configure_logging(settings.log_format)
    asyncio.run(seed_demo_bank(settings))
