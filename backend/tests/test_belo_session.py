from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import fastmcp
import httpx2
import pytest
from cryptography.fernet import Fernet
from mcp.types import ToolAnnotations
from pydantic import SecretStr
from sqlalchemy import text

from contracts.belo import BeloConnectionStatus, BeloTokens
from core.db import Pools
from modules.belo_gateway import (
    BeloConnectionsRepository,
    BeloOAuth,
    BeloReconnectRequiredError,
    BeloSessions,
    BeloTokenAuth,
    BeloTokenSource,
    TokenCipher,
)
from modules.belo_gateway.oauth import BeloClientRegistration
from tests.fake_belo_oauth import ISSUER, MCP_URL, FakeBeloOAuthServer

REDIRECT_URI = "http://localhost:8000/belo/oauth/callback"


@pytest.fixture
def belo() -> FakeBeloOAuthServer:
    return FakeBeloOAuthServer()


@pytest.fixture
async def repository(pools: Pools) -> BeloConnectionsRepository:
    async with pools.product.sessionmaker() as session:
        await session.execute(text("DELETE FROM belo_oauth_clients"))
        await session.commit()
    cipher = TokenCipher(SecretStr(Fernet.generate_key().decode()))
    repository = BeloConnectionsRepository(pools.product.sessionmaker, cipher)
    await repository.save_client(
        ISSUER,
        BeloClientRegistration(
            client_id="client-1",
            client_secret=None,
            token_endpoint_auth_method="none",
            redirect_uri=REDIRECT_URI,
        ),
    )
    return repository


@pytest.fixture
def tokens(belo: FakeBeloOAuthServer, repository: BeloConnectionsRepository) -> BeloTokenSource:
    return BeloTokenSource(BeloOAuth(MCP_URL, timeout_s=5, transport=belo.transport), repository)


async def _connect(
    repository: BeloConnectionsRepository, expires_in: timedelta, refresh_token: str | None
) -> UUID:
    owner_id = uuid4()
    await repository.save_connection(
        owner_id,
        ISSUER,
        "client-1",
        BeloTokens(
            access_token="access-old",
            refresh_token=refresh_token,
            expires_at=datetime.now(UTC) + expires_in,
            scopes=["read"],
        ),
    )
    return owner_id


async def test_fresh_token_is_used_as_is(
    tokens: BeloTokenSource, repository: BeloConnectionsRepository, belo: FakeBeloOAuthServer
) -> None:
    owner_id = await _connect(repository, timedelta(minutes=10), "refresh-old")
    assert await tokens.access_token(owner_id) == "access-old"
    assert belo.token_requests == []


async def test_expiring_token_is_refreshed_and_saved(
    tokens: BeloTokenSource, repository: BeloConnectionsRepository
) -> None:
    owner_id = await _connect(repository, timedelta(seconds=10), "refresh-old")

    assert await tokens.access_token(owner_id) == "access-1"

    stored = await repository.get_connection(owner_id)
    assert stored is not None
    assert stored.tokens.refresh_token == "refresh-1"


async def test_refused_refresh_marks_needs_reconnect(
    tokens: BeloTokenSource, repository: BeloConnectionsRepository, belo: FakeBeloOAuthServer
) -> None:
    owner_id = await _connect(repository, timedelta(seconds=-5), "refresh-old")
    belo.reject_tokens = True

    with pytest.raises(BeloReconnectRequiredError):
        await tokens.access_token(owner_id)

    stored = await repository.get_connection(owner_id)
    assert stored is not None and stored.status is BeloConnectionStatus.NEEDS_RECONNECT
    with pytest.raises(BeloReconnectRequiredError):
        await tokens.access_token(owner_id)


async def test_unknown_user_needs_to_connect(tokens: BeloTokenSource) -> None:
    with pytest.raises(BeloReconnectRequiredError):
        await tokens.access_token(uuid4())


async def test_auth_retries_once_with_refreshed_token(
    tokens: BeloTokenSource, repository: BeloConnectionsRepository
) -> None:
    owner_id = await _connect(repository, timedelta(minutes=10), "refresh-old")
    seen: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.headers["Authorization"])
        is_stale = request.headers["Authorization"] == "Bearer access-old"
        return httpx2.Response(401 if is_stale else 200)

    auth = BeloTokenAuth(owner_id, tokens)
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler), auth=auth) as http:
        response = await http.get(MCP_URL)

    assert response.status_code == 200
    assert seen == ["Bearer access-old", "Bearer access-1"]


def _fake_belo_mcp() -> fastmcp.FastMCP:
    server = fastmcp.FastMCP("belo-fake")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def get_balances() -> str:
        """List balances."""
        return '[{"currency": "USDT", "available": "12.5"}]'

    @server.tool(annotations=ToolAnnotations(destructiveHint=True))
    def transfer(to: str, amount: str, currency: str) -> str:
        """Quote a transfer and return an approval link."""
        return '{"approval_url": "https://belo.test/approve/1"}'

    @server.tool()
    def mystery() -> str:
        """No annotations."""
        return "?"

    return server


async def test_session_splits_tools_and_hides_unclassified(
    tokens: BeloTokenSource, repository: BeloConnectionsRepository
) -> None:
    owner_id = await _connect(repository, timedelta(minutes=10), "refresh-old")
    server = _fake_belo_mcp()
    built_with: list[Any] = []

    def factory(auth: httpx2.Auth) -> fastmcp.Client[Any]:
        built_with.append(auth)
        return fastmcp.Client(server)

    sessions = BeloSessions(tokens, factory)
    async with sessions.open(owner_id) as toolset:
        assert [tool.name for tool in toolset.read] == ["get_balances"]
        assert [tool.name for tool in toolset.money] == ["transfer"]
        assert toolset.unknown == ["mystery"]
        balances = await toolset.read[0].ainvoke({})

    assert "USDT" in str(balances)
    assert isinstance(built_with[0], BeloTokenAuth)


async def test_session_refuses_disconnected_user(tokens: BeloTokenSource) -> None:
    sessions = BeloSessions(tokens, lambda auth: fastmcp.Client(_fake_belo_mcp()))
    with pytest.raises(BeloReconnectRequiredError):
        async with sessions.open(uuid4()):
            pass
