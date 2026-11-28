from uuid import uuid4

from contracts.gmail import GmailConnectionStatus
from core.db import Pools
from modules.mail_gateway import GmailConnectionsRepository


async def test_repository_round_trips_one_connection(pools: Pools) -> None:
    repository = GmailConnectionsRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    account_id = f"ca_{uuid4().hex}"

    await repository.upsert_initiated(owner_id, account_id)
    await repository.mark_status(owner_id, GmailConnectionStatus.ACTIVE, "user@example.com")
    await repository.set_trigger(owner_id, "ti_123")

    stored = await repository.by_account(account_id)
    assert stored is not None
    assert stored.owner_id == owner_id
    assert stored.status == GmailConnectionStatus.ACTIVE
    assert stored.trigger_id == "ti_123"
    assert stored.email_address == "user@example.com"
    assert stored.connected_at is not None

    await repository.delete(owner_id)
    assert await repository.by_owner(owner_id) is None


async def test_upsert_initiated_resets_a_previous_connection(pools: Pools) -> None:
    repository = GmailConnectionsRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    await repository.upsert_initiated(owner_id, f"ca_{uuid4().hex}")
    await repository.mark_status(owner_id, GmailConnectionStatus.ACTIVE, "old@example.com")
    await repository.set_trigger(owner_id, "ti_old")

    new_account_id = f"ca_{uuid4().hex}"
    await repository.upsert_initiated(owner_id, new_account_id)

    stored = await repository.by_owner(owner_id)
    assert stored is not None
    assert stored.connected_account_id == new_account_id
    assert stored.status == GmailConnectionStatus.INITIATED
    assert stored.trigger_id is None
    assert stored.email_address is None
    await repository.delete(owner_id)
