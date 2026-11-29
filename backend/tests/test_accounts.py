from uuid import UUID

from clients.belo_gateway import BeloGatewayClient
from core.db import Pools
from modules.accounts import AccountsService
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from tests.fake_statements import statements_client


def accounts_service(pools: Pools) -> AccountsService:
    gateway = BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
    return AccountsService(BeloGatewayClient(gateway), statements_client())


async def test_demo_owner_has_three_balances(pools: Pools, owner_id: UUID) -> None:
    balances = await accounts_service(pools).balances(owner_id)
    assert {balance.account_id for balance in balances} == {"clp-main", "usd-main", "usdc-main"}
