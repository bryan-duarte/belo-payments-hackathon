from dataclasses import dataclass

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from core.config import DbSettings

ASYNC_DRIVER_SCHEME = "postgresql+psycopg://"
SYNC_DRIVER_SCHEME = "postgresql://"


def to_async_dsn(dsn: str) -> str:
    if dsn.startswith(ASYNC_DRIVER_SCHEME):
        return dsn
    return ASYNC_DRIVER_SCHEME + dsn.removeprefix(SYNC_DRIVER_SCHEME)


def to_sync_dsn(dsn: str) -> str:
    return dsn.replace(ASYNC_DRIVER_SCHEME, SYNC_DRIVER_SCHEME)


@dataclass(frozen=True)
class DatabasePool:
    engine: AsyncEngine
    sessionmaker: async_sessionmaker[AsyncSession]


@dataclass(frozen=True)
class Pools:
    product: DatabasePool
    agent: DatabasePool
    audit: DatabasePool

    async def dispose(self) -> None:
        await self.product.engine.dispose()
        await self.agent.engine.dispose()
        await self.audit.engine.dispose()


def _database_pool(dsn: str, settings: DbSettings) -> DatabasePool:
    engine = create_async_engine(
        to_async_dsn(dsn),
        pool_size=settings.pool_size,
        max_overflow=settings.max_overflow,
        pool_pre_ping=True,
    )
    return DatabasePool(
        engine=engine, sessionmaker=async_sessionmaker(engine, expire_on_commit=False)
    )


def build_pools(settings: DbSettings) -> Pools:
    return Pools(
        product=_database_pool(settings.product_url, settings),
        agent=_database_pool(settings.agent_url, settings),
        audit=_database_pool(settings.audit_url, settings),
    )
