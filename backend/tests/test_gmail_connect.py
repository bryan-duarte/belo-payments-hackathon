from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from api.deps import get_current_user
from api.routers.gmail import gmail_router
from clients.gmail import GmailClient
from contracts.auth import CurrentUser
from contracts.gmail import GmailConnectionStatus
from core.config import ComposioSettings
from core.db import Pools
from modules.mail_gateway import (
    GmailAlreadyConnectedError,
    GmailConnectionsRepository,
    GmailNotConnectedError,
    GmailService,
)
from tests.fake_gmail_provider import REDIRECT_URL, FakeGmailProvider


@pytest.fixture
def provider() -> FakeGmailProvider:
    return FakeGmailProvider()


@pytest.fixture
def service(pools: Pools, provider: FakeGmailProvider) -> GmailService:
    settings = ComposioSettings(gmail_auth_config_id="ac_test")
    return GmailService(
        provider, GmailConnectionsRepository(pools.product.sessionmaker), settings, 1_000_000
    )


async def _connect(service: GmailService, provider: FakeGmailProvider, owner_id: UUID) -> str:
    start = await service.start_connect(owner_id)
    assert start.redirect_url == REDIRECT_URL
    return provider.links[-1]


async def test_confirm_activates_the_connection_and_creates_one_trigger(
    service: GmailService, provider: FakeGmailProvider
) -> None:
    owner_id = uuid4()
    account_id = await _connect(service, provider, owner_id)

    first = await service.confirm(owner_id, account_id)
    second = await service.confirm(owner_id, account_id)

    assert first.status == GmailConnectionStatus.ACTIVE
    assert first.email_address == "owner@example.com"
    assert first.connected_at is not None
    assert second == first
    assert provider.triggers == ["ti_1"]
    await service.disconnect(owner_id)


async def test_confirm_rejects_an_account_of_another_owner(
    service: GmailService, provider: FakeGmailProvider
) -> None:
    owner_id, intruder_id = uuid4(), uuid4()
    account_id = await _connect(service, provider, owner_id)

    with pytest.raises(GmailNotConnectedError):
        await service.confirm(intruder_id, account_id)

    assert provider.triggers == []
    await service.disconnect(owner_id)


async def test_confirm_keeps_a_pending_connection_without_trigger(
    service: GmailService, provider: FakeGmailProvider
) -> None:
    owner_id = uuid4()
    account_id = await _connect(service, provider, owner_id)
    provider.account_status_value = "INITIALIZING"

    state = await service.confirm(owner_id, account_id)

    assert state.status == GmailConnectionStatus.INITIATED
    assert provider.triggers == []
    await service.disconnect(owner_id)


async def test_connect_refuses_an_active_connection(
    service: GmailService, provider: FakeGmailProvider
) -> None:
    owner_id = uuid4()
    await service.confirm(owner_id, await _connect(service, provider, owner_id))

    with pytest.raises(GmailAlreadyConnectedError):
        await service.start_connect(owner_id)
    await service.disconnect(owner_id)


async def test_disconnect_deletes_the_provider_account(
    service: GmailService, provider: FakeGmailProvider
) -> None:
    owner_id = uuid4()
    account_id = await _connect(service, provider, owner_id)

    await service.disconnect(owner_id)

    assert provider.deleted_accounts == [account_id]
    assert (await service.status(owner_id)).status == GmailConnectionStatus.DISCONNECTED


async def test_connect_route_returns_the_redirect_url(service: GmailService) -> None:
    owner_id = uuid4()
    app = FastAPI()
    app.include_router(gmail_router)
    app.state.clients = SimpleNamespace(gmail=GmailClient(service))
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=owner_id, email="owner@example.com"
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        connect = await http.post("/gmail/connect")
        status = await http.get("/gmail/status")

    assert connect.status_code == 200
    assert connect.json() == {"redirect_url": REDIRECT_URL}
    assert status.json()["status"] == "initiated"
    await service.disconnect(owner_id)
