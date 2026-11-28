import asyncio
from functools import partial
from uuid import uuid4

import pytest
from pydantic import SecretStr, ValidationError

from clients.accounts import AccountsClient
from clients.auth import AuthClient
from clients.belo_gateway import BeloGatewayClient
from contracts.auth import NicknameLoginRequest
from core.config import JwtSettings
from core.db import Pools
from modules.accounts import AccountsService
from modules.auth import AuthService, UsersRepository
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.demo_access import DemoAccessService, OpenSignupDisabledError
from scripts.seed_demo_bank import DEMO_ACCOUNT_BALANCES, seed_bank_for
from tests.fake_statements import statements_client

JWT = JwtSettings(secret=SecretStr("test-secret-that-is-long-enough-for-hs256"))


def _service(pools: Pools, open_signup: bool) -> tuple[DemoAccessService, AuthClient]:
    sessionmaker = pools.product.sessionmaker
    auth = AuthClient(AuthService(UsersRepository(sessionmaker), JWT))
    seeder = partial(seed_bank_for, sessionmaker=sessionmaker)
    return DemoAccessService(open_signup, auth, seeder), auth


def _nickname() -> str:
    return f"judge_{uuid4().hex[:8]}"


async def test_closed_signup_refuses_nicknames(pools: Pools) -> None:
    service, _ = _service(pools, open_signup=False)
    assert service.config().open_signup is False
    with pytest.raises(OpenSignupDisabledError):
        await service.enter(_nickname())


async def test_nickname_gets_its_own_seeded_bank(pools: Pools) -> None:
    service, auth = _service(pools, open_signup=True)
    token = await service.enter(_nickname())
    user = await auth.user_from_token(token.access_token)
    gateway = BeloGatewayClient(
        BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
    )
    balances = await AccountsClient(AccountsService(gateway, statements_client())).balances(
        user.user_id
    )
    assert {balance.currency: balance.available for balance in balances} == DEMO_ACCOUNT_BALANCES
    assert user.nickname is not None


async def test_same_nickname_reopens_the_same_account(pools: Pools) -> None:
    service, auth = _service(pools, open_signup=True)
    nickname = _nickname()
    tokens = await asyncio.gather(service.enter(nickname), service.enter(nickname))
    users = [await auth.user_from_token(token.access_token) for token in tokens]
    assert users[0].user_id == users[1].user_id


def test_nickname_is_normalized_and_validated() -> None:
    assert NicknameLoginRequest(nickname=" @Ada_L ").nickname == "ada_l"
    with pytest.raises(ValidationError):
        NicknameLoginRequest(nickname="no spaces allowed")
