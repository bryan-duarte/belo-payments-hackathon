from datetime import UTC, datetime, timedelta
from uuid import UUID

from contracts.belo import (
    BeloConnectFailure,
    BeloConnectionState,
    BeloConnectionStatus,
    BeloConnectResult,
    BeloConnectStart,
    BeloTokens,
)
from core.logging_config import get_logger
from modules.belo_gateway.connections import BeloConnectionsRepository
from modules.belo_gateway.errors import BeloTokenRequestError, BeloUnavailableError
from modules.belo_gateway.oauth import (
    BeloAuthServer,
    BeloClientRegistration,
    BeloOAuth,
    new_pkce_pair,
    new_state,
)

logger = get_logger(__name__)

ACCESS_DENIED_ERROR = "access_denied"
DEMO_ISSUER = "demo://belo"
DEMO_CLIENT_ID = "kalendium-demo"
DEMO_READ_SCOPES = ("accounts:read", "transactions:read", "cards:read", "end-users:read")


class BeloConnectionService:
    """Connects a user's Belo account through OAuth and keeps their tokens."""

    def __init__(
        self,
        oauth: BeloOAuth,
        repository: BeloConnectionsRepository,
        redirect_uri: str,
        client_name: str,
        operate_scopes: list[str],
        state_ttl: timedelta,
    ) -> None:
        self._oauth = oauth
        self._repository = repository
        self._redirect_uri = redirect_uri
        self._client_name = client_name
        self._operate_scopes = frozenset(operate_scopes)
        self._state_ttl = state_ttl
        self._server: BeloAuthServer | None = None

    async def start_connect(self, owner_id: UUID, operate: bool = False) -> BeloConnectStart:
        server = await self._auth_server()
        client = await self._ensure_client(server)
        state, pkce = new_state(), new_pkce_pair()
        await self._repository.add_pending(
            state, owner_id, server.issuer, client.client_id, pkce.verifier
        )
        requested_scopes = self._requested_scopes(server.scopes, operate)
        logger.info("belo_connect_started", owner_id=str(owner_id), operate=operate)
        return BeloConnectStart(
            authorize_url=self._oauth.authorize_url(server, client, state, pkce, requested_scopes)
        )

    async def finish_connect(
        self, state: str, code: str | None, error: str | None, issuer: str | None
    ) -> BeloConnectResult:
        pending = await self._repository.pop_pending(state)
        if pending is None or self._is_expired(pending.created_at):
            return _failed(None, BeloConnectFailure.EXPIRED_STATE)
        if error is not None or code is None:
            failure = (
                BeloConnectFailure.ACCESS_DENIED
                if error == ACCESS_DENIED_ERROR
                else BeloConnectFailure.OAUTH_ERROR
            )
            return _failed(pending.owner_id, failure)
        try:
            server = await self._auth_server()
        except BeloUnavailableError:
            return _failed(pending.owner_id, BeloConnectFailure.EXCHANGE_FAILED)
        if issuer is not None and issuer.rstrip("/") != server.issuer:
            return _failed(pending.owner_id, BeloConnectFailure.ISSUER_MISMATCH)
        client = await self._repository.get_client(server.issuer)
        if client is None or client.client_id != pending.client_id:
            return _failed(pending.owner_id, BeloConnectFailure.EXPIRED_STATE)
        try:
            tokens = await self._oauth.exchange_code(server, client, code, pending.code_verifier)
        except (BeloTokenRequestError, BeloUnavailableError) as exchange_error:
            logger.warning(
                "belo_code_exchange_failed",
                owner_id=str(pending.owner_id),
                oauth_error=getattr(exchange_error, "oauth_error", None),
            )
            return _failed(pending.owner_id, BeloConnectFailure.EXCHANGE_FAILED)
        await self._repository.save_connection(
            pending.owner_id, server.issuer, client.client_id, tokens
        )
        logger.info("belo_connected", owner_id=str(pending.owner_id), scopes=tokens.scopes)
        return BeloConnectResult(owner_id=pending.owner_id, failure=None)

    async def connect_demo(self, owner_id: UUID, operate: bool) -> BeloConnectionState:
        """A simulated connection for a demo account. It never talks to Belo."""
        scopes = [*DEMO_READ_SCOPES, *(sorted(self._operate_scopes) if operate else [])]
        tokens = BeloTokens(access_token="demo", refresh_token=None, expires_at=None, scopes=scopes)
        await self._repository.save_connection(owner_id, DEMO_ISSUER, DEMO_CLIENT_ID, tokens)
        logger.info("belo_demo_connected", owner_id=str(owner_id), operate=operate)
        return await self.status(owner_id)

    async def status(self, owner_id: UUID) -> BeloConnectionState:
        connection = await self._repository.get_connection(owner_id)
        if connection is None:
            return BeloConnectionState(
                status=BeloConnectionStatus.DISCONNECTED,
                scopes=[],
                can_operate=None,
                connected_at=None,
            )
        return BeloConnectionState(
            status=connection.status,
            scopes=connection.tokens.scopes,
            can_operate=self._can_operate(connection.tokens.scopes),
            connected_at=connection.connected_at,
        )

    async def disconnect(self, owner_id: UUID) -> None:
        connection = await self._repository.get_connection(owner_id)
        if connection is None:
            return
        await self._repository.delete_connection(owner_id)
        if connection.issuer == DEMO_ISSUER:
            logger.info("belo_disconnected", owner_id=str(owner_id))
            return
        await self._revoke_quietly(connection.issuer, connection.tokens.refresh_token)
        await self._revoke_quietly(connection.issuer, connection.tokens.access_token)
        logger.info("belo_disconnected", owner_id=str(owner_id))

    async def sweep_expired_states(self) -> int:
        return await self._repository.delete_pending_older_than(self._state_ttl)

    async def _auth_server(self) -> BeloAuthServer:
        if self._server is None:
            self._server = await self._oauth.discover()
        return self._server

    async def _ensure_client(self, server: BeloAuthServer) -> BeloClientRegistration:
        stored = await self._repository.get_client(server.issuer)
        if stored is not None and stored.redirect_uri == self._redirect_uri:
            return stored
        client = await self._oauth.register(server, self._redirect_uri, self._client_name)
        await self._repository.save_client(server.issuer, client)
        logger.info("belo_client_registered", issuer=server.issuer)
        return client

    async def _revoke_quietly(self, issuer: str, token: str | None) -> None:
        if token is None:
            return
        try:
            server = await self._auth_server()
            client = await self._repository.get_client(issuer)
            if client is not None:
                await self._oauth.revoke(server, client, token)
        except Exception:
            logger.warning("belo_revoke_failed", exc_info=True)

    def _requested_scopes(self, offered_scopes: list[str], operate: bool) -> list[str]:
        if operate:
            return offered_scopes
        return [scope for scope in offered_scopes if scope not in self._operate_scopes]

    def _can_operate(self, scopes: list[str]) -> bool | None:
        if not self._operate_scopes or not scopes:
            return None
        return bool(self._operate_scopes.intersection(scopes))

    def _is_expired(self, created_at: datetime) -> bool:
        return datetime.now(UTC) - created_at > self._state_ttl


def _failed(owner_id: UUID | None, failure: BeloConnectFailure) -> BeloConnectResult:
    return BeloConnectResult(owner_id=owner_id, failure=failure)
