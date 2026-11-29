from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import text

from api.deps import get_current_user
from api.routers.belo import belo_callback_router, belo_router
from clients.belo_connection import BeloConnectionClient
from contracts.auth import CurrentUser
from contracts.belo import BeloConnectFailure, BeloConnectionStatus
from core.config import BeloSettings
from core.db import Pools
from modules.belo_gateway import (
    BeloConnectionService,
    BeloConnectionsRepository,
    BeloOAuth,
    TokenCipher,
)
from tests.fake_belo_oauth import AUTHORIZE_URL, ISSUER, MCP_URL, FakeBeloOAuthServer

REDIRECT_URI = "http://localhost:8000/belo/oauth/callback"
CONSOLE_URL = "http://localhost:3000"


@pytest.fixture
def belo() -> FakeBeloOAuthServer:
    return FakeBeloOAuthServer()


@pytest.fixture
def repository(pools: Pools) -> BeloConnectionsRepository:
    cipher = TokenCipher(SecretStr(Fernet.generate_key().decode()))
    return BeloConnectionsRepository(pools.product.sessionmaker, cipher)


@pytest.fixture
async def clean_belo_tables(pools: Pools) -> None:
    async with pools.product.sessionmaker() as session:
        await session.execute(text("DELETE FROM belo_oauth_clients"))
        await session.commit()


@pytest.fixture
def service(
    belo: FakeBeloOAuthServer, repository: BeloConnectionsRepository, clean_belo_tables: None
) -> BeloConnectionService:
    return _service(belo, repository)


def _service(
    belo: FakeBeloOAuthServer,
    repository: BeloConnectionsRepository,
    state_ttl: timedelta = timedelta(minutes=10),
) -> BeloConnectionService:
    return BeloConnectionService(
        oauth=BeloOAuth(MCP_URL, timeout_s=5, transport=belo.transport),
        repository=repository,
        redirect_uri=REDIRECT_URI,
        client_name="Belo Payments Agent (tests)",
        operate_scopes=["operate"],
        state_ttl=state_ttl,
    )


async def _authorize(
    service: BeloConnectionService, belo: FakeBeloOAuthServer, owner_id: UUID
) -> tuple[str, str]:
    start = await service.start_connect(owner_id, operate=True)
    query = parse_qs(urlparse(start.authorize_url).query)
    code = belo.issue_code(query["code_challenge"][0])
    return query["state"][0], code


async def test_start_connect_builds_pkce_authorize_url(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    start = await service.start_connect(uuid4())
    url = urlparse(start.authorize_url)
    query = parse_qs(url.query)
    assert f"{url.scheme}://{url.netloc}{url.path}" == AUTHORIZE_URL
    assert query["client_id"] == ["client-1"]
    assert query["redirect_uri"] == [REDIRECT_URI]
    assert query["code_challenge_method"] == ["S256"]
    assert query["resource"] == [MCP_URL]
    assert query["scope"] == ["read"]
    assert len(query["state"][0]) >= 40


async def test_connect_asks_for_operate_scopes_only_when_the_user_opts_in(
    service: BeloConnectionService,
) -> None:
    start = await service.start_connect(uuid4(), operate=True)

    assert parse_qs(urlparse(start.authorize_url).query)["scope"] == ["read operate"]


async def test_connect_route_takes_the_operate_choice_as_a_query_parameter(
    service: BeloConnectionService,
) -> None:
    app = FastAPI()
    app.include_router(belo_router)
    app.state.clients = SimpleNamespace(belo_connection=BeloConnectionClient(service))
    app.dependency_overrides[get_current_user] = _signed_in_user

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        read_only = await http.post("/belo/connect")
        operate = await http.post("/belo/connect", params={"operate": "true"})

    assert _scope_of(read_only.json()["authorize_url"]) == ["read"]
    assert _scope_of(operate.json()["authorize_url"]) == ["read operate"]


def _signed_in_user() -> CurrentUser:
    return CurrentUser(user_id=uuid4(), email="owner@example.com")


def _scope_of(authorize_url: str) -> list[str]:
    return parse_qs(urlparse(authorize_url).query)["scope"]


async def test_client_registers_only_once(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    await service.start_connect(uuid4())
    await service.start_connect(uuid4())
    assert belo.registrations == 1


async def test_callback_stores_encrypted_tokens(
    service: BeloConnectionService, belo: FakeBeloOAuthServer, pools: Pools
) -> None:
    owner_id = uuid4()
    state, code = await _authorize(service, belo, owner_id)

    result = await service.finish_connect(state, code, error=None, issuer=ISSUER)

    assert result.failure is None and result.owner_id == owner_id
    connection = await service.status(owner_id)
    assert connection.status is BeloConnectionStatus.CONNECTED
    assert connection.scopes == ["read", "operate"]
    assert connection.can_operate is True
    async with pools.product.sessionmaker() as session:
        row = (
            await session.execute(
                text(
                    "SELECT access_token_enc, refresh_token_enc FROM belo_connections "
                    "WHERE owner_id = :owner_id"
                ),
                {"owner_id": owner_id},
            )
        ).one()
    assert "access-" not in row.access_token_enc
    assert "refresh-" not in row.refresh_token_enc


async def test_read_only_grant_cannot_operate(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    belo.granted_scope = "read"
    owner_id = uuid4()
    state, code = await _authorize(service, belo, owner_id)
    await service.finish_connect(state, code, error=None, issuer=None)
    assert (await service.status(owner_id)).can_operate is False


async def test_replayed_state_is_rejected(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    state, code = await _authorize(service, belo, uuid4())
    await service.finish_connect(state, code, error=None, issuer=None)

    replay = await service.finish_connect(state, code, error=None, issuer=None)

    assert replay.failure is BeloConnectFailure.EXPIRED_STATE


async def test_old_state_is_rejected(
    belo: FakeBeloOAuthServer, repository: BeloConnectionsRepository, clean_belo_tables: None
) -> None:
    service = _service(belo, repository, state_ttl=timedelta(seconds=-1))
    state, code = await _authorize(service, belo, uuid4())
    result = await service.finish_connect(state, code, error=None, issuer=None)
    assert result.failure is BeloConnectFailure.EXPIRED_STATE


async def test_user_denial_is_reported(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    state, _ = await _authorize(service, belo, uuid4())
    result = await service.finish_connect(state, None, error="access_denied", issuer=None)
    assert result.failure is BeloConnectFailure.ACCESS_DENIED


async def test_wrong_issuer_is_rejected(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    state, code = await _authorize(service, belo, uuid4())
    result = await service.finish_connect(state, code, error=None, issuer="https://evil.test")
    assert result.failure is BeloConnectFailure.ISSUER_MISMATCH
    assert belo.token_requests == []


async def test_rejected_exchange_is_reported(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    owner_id = uuid4()
    state, code = await _authorize(service, belo, owner_id)
    belo.reject_tokens = True
    result = await service.finish_connect(state, code, error=None, issuer=None)
    assert result.failure is BeloConnectFailure.EXCHANGE_FAILED
    assert (await service.status(owner_id)).status is BeloConnectionStatus.DISCONNECTED


async def test_disconnect_deletes_and_revokes(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    owner_id = uuid4()
    state, code = await _authorize(service, belo, owner_id)
    await service.finish_connect(state, code, error=None, issuer=None)

    await service.disconnect(owner_id)

    assert (await service.status(owner_id)).status is BeloConnectionStatus.DISCONNECTED
    assert set(belo.revoked) == {"access-1", "refresh-1"}


async def test_refresh_keeps_refresh_token_when_not_rotated(belo: FakeBeloOAuthServer) -> None:
    belo.rotate_refresh_token = False
    oauth = BeloOAuth(MCP_URL, timeout_s=5, transport=belo.transport)
    server = await oauth.discover()
    client = await oauth.register(server, REDIRECT_URI, "tests")

    tokens = await oauth.refresh(server, client, "refresh-old")

    assert tokens.access_token == "access-1"
    assert tokens.refresh_token == "refresh-old"
    assert tokens.expires_at is not None


async def test_callback_route_redirects_to_console(
    service: BeloConnectionService, belo: FakeBeloOAuthServer
) -> None:
    app = FastAPI()
    app.include_router(belo_callback_router)
    app.state.clients = SimpleNamespace(belo_connection=BeloConnectionClient(service))
    app.state.settings = SimpleNamespace(belo=SimpleNamespace(console_url=CONSOLE_URL))
    state, code = await _authorize(service, belo, uuid4())

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        connected = await http.get("/belo/oauth/callback", params={"state": state, "code": code})
        replayed = await http.get("/belo/oauth/callback", params={"state": state, "code": code})

    assert connected.status_code == 302
    assert connected.headers["location"] == f"{CONSOLE_URL}/belo?status=connected"
    assert replayed.headers["location"] == f"{CONSOLE_URL}/belo?status=error&reason=expired_state"


def test_the_open_belo_link_goes_to_belo_and_not_to_this_console() -> None:
    settings = BeloSettings(_env_file=None, token_key=SecretStr(Fernet.generate_key().decode()))

    assert (settings.app_url, settings.console_url) == ("https://belo.app", CONSOLE_URL)
