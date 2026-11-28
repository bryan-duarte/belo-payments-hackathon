import asyncio

from core.config import Settings
from core.db import build_pools
from core.logging_config import configure_logging, get_logger
from modules.auth import AuthService, UsersRepository

logger = get_logger(__name__)


class DemoPasswordMissingError(Exception):
    pass


async def seed_demo_user(settings: Settings) -> None:
    if settings.demo.user_password is None:
        raise DemoPasswordMissingError("set BELO_DEMO__USER_PASSWORD to seed the demo user")
    pools = build_pools(settings.db)
    try:
        auth_service = AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt)
        demo_user = await auth_service.ensure_user_with_password(
            settings.demo.user_email, settings.demo.user_password.get_secret_value()
        )
        logger.info("demo_user_ready", user_id=str(demo_user.user_id), email=demo_user.email)
    finally:
        await pools.dispose()


if __name__ == "__main__":
    settings = Settings()
    configure_logging(settings.log_format)
    asyncio.run(seed_demo_user(settings))
