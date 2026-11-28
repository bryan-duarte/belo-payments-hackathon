from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pytest

from core.config import DbSettings
from core.db import Pools, build_pools
from scripts.seed_demo_bank import seed_bank_for


@pytest.fixture
async def pools() -> AsyncIterator[Pools]:
    database_pools = build_pools(DbSettings())
    yield database_pools
    await database_pools.dispose()


@pytest.fixture
async def owner_id(pools: Pools) -> UUID:
    fresh_owner_id = uuid4()
    await seed_bank_for(fresh_owner_id, pools.product.sessionmaker)
    return fresh_owner_id
