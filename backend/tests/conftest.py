import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg import sql

from core.config import DbSettings
from core.db import Pools, build_pools
from core.db.engine import to_sync_dsn
from modules.auth.models import UserRow
from scripts.seed_demo_bank import seed_bank_for

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_SUFFIX = os.environ.get("BELO_TEST_DB_SUFFIX", "_test")
DB_URL_FIELDS = ("product_url", "agent_url", "audit_url", "audit_admin_url")
ADMIN_URL_FIELDS = ("product_url", "agent_url", "audit_admin_url")
MIGRATION_SECTIONS = ("product", "agent", "audit")
MAINTENANCE_DB = "postgres"


def _with_database(url: str, name: str) -> str:
    return urlunsplit(urlsplit(url)._replace(path=f"/{name}"))


def _database_name(url: str) -> str:
    return urlsplit(url).path.lstrip("/")


def _isolate_test_databases() -> None:
    """Point every BELO_DB__* URL at a `<name>_test` database before any settings load.

    Tests used to share the developer `.env` database, so the live dispatcher ran their rows.
    """
    if not TEST_DB_SUFFIX.startswith("_test"):
        raise RuntimeError("BELO_TEST_DB_SUFFIX must start with '_test'")
    dev_settings = DbSettings()
    for field in DB_URL_FIELDS:
        dev_url = getattr(dev_settings, field)
        test_url = _with_database(dev_url, _database_name(dev_url) + TEST_DB_SUFFIX)
        if test_url == dev_url:
            raise RuntimeError(f"tests must not use the dev database ({field})")
        os.environ[f"BELO_DB__{field.upper()}"] = test_url


def _ensure_database(admin_url: str) -> None:
    sync_url = to_sync_dsn(admin_url)
    name = _database_name(sync_url)
    with psycopg.connect(_with_database(sync_url, MAINTENANCE_DB), autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
        ).fetchone()
        if exists is None:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


_isolate_test_databases()


def pytest_sessionstart(session: pytest.Session) -> None:
    test_settings = DbSettings()
    for field in ADMIN_URL_FIELDS:
        _ensure_database(getattr(test_settings, field))
    for section in MIGRATION_SECTIONS:
        subprocess.run(
            [sys.executable, "-m", "alembic", "-n", section, "upgrade", "head"],
            cwd=BACKEND_DIR,
            check=True,
            capture_output=True,
        )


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


@pytest.fixture
async def user_id(pools: Pools) -> UUID:
    """A stored user, for code that only serves owners found in `users`."""
    stored_user_id = uuid4()
    async with pools.product.sessionmaker() as session, session.begin():
        session.add(
            UserRow(id=stored_user_id, email=f"{stored_user_id}@example.com", password_hash="x")
        )
    return stored_user_id
