import asyncio

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.auth import CurrentUser
from core.config import Settings
from core.db import build_pools
from core.logging_config import configure_logging, get_logger
from modules.auth import AuthService, UsersRepository
from scripts.errors import DemoPasswordMissingError

logger = get_logger(__name__)


async def ensure_demo_user(
    settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]
) -> CurrentUser:
    if settings.demo.user_password is None:
        raise DemoPasswordMissingError("set BELO_DEMO__USER_PASSWORD to seed the demo user")
    auth_service = AuthService(UsersRepository(sessionmaker), settings.jwt)
    return await auth_service.ensure_user_with_password(
        settings.demo.user_email, settings.demo.user_password.get_secret_value()
    )


async def seed_demo_user(settings: Settings) -> None:
    pools = build_pools(settings.db)
    try:
        demo_user = await ensure_demo_user(settings, pools.product.sessionmaker)
        logger.info("demo_user_ready", user_id=str(demo_user.user_id), email=demo_user.email)
    finally:
        await pools.dispose()


if __name__ == "__main__":
    settings = Settings()
    configure_logging(settings.log_format)
    asyncio.run(seed_demo_user(settings))
