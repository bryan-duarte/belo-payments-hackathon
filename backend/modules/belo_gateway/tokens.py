import asyncio
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import NoReturn
from uuid import UUID

from contracts.belo import BeloConnectionStatus, BeloTokens
from core.logging_config import get_logger
from modules.belo_gateway.connections import BeloConnectionsRepository, StoredConnection
from modules.belo_gateway.errors import BeloReconnectRequiredError, BeloTokenRequestError
from modules.belo_gateway.oauth import BeloAuthServer, BeloOAuth

logger = get_logger(__name__)

REFRESH_MARGIN = timedelta(seconds=60)


class BeloTokenSource:
    """Hands out a valid access token per user, refreshing it shortly before it expires.

    Refreshes are serialized per owner inside this process, because Belo may rotate the
    refresh token and two concurrent refreshes would invalidate each other.
    """

    def __init__(self, oauth: BeloOAuth, repository: BeloConnectionsRepository) -> None:
        self._oauth = oauth
        self._repository = repository
        self._locks: defaultdict[UUID, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._server: BeloAuthServer | None = None

    async def access_token(self, owner_id: UUID) -> str:
        connection = await self._usable_connection(owner_id)
        if not _expires_soon(connection.tokens):
            return connection.tokens.access_token
        return await self._refresh(owner_id, stale_access_token=connection.tokens.access_token)

    async def refresh_rejected(self, owner_id: UUID, rejected_access_token: str) -> str:
        return await self._refresh(owner_id, stale_access_token=rejected_access_token)

    async def _refresh(self, owner_id: UUID, stale_access_token: str) -> str:
        async with self._locks[owner_id]:
            connection = await self._usable_connection(owner_id)
            already_refreshed = connection.tokens.access_token != stale_access_token
            if already_refreshed and not _expires_soon(connection.tokens):
                return connection.tokens.access_token
            if connection.tokens.refresh_token is None:
                await self._give_up(owner_id, reason="no_refresh_token")
            server = await self._auth_server()
            client = await self._repository.get_client(connection.issuer)
            if client is None:
                await self._give_up(owner_id, reason="client_registration_missing")
            try:
                tokens = await self._oauth.refresh(server, client, connection.tokens.refresh_token)
            except BeloTokenRequestError as refused:
                await self._give_up(owner_id, reason=refused.oauth_error or "refresh_refused")
            await self._repository.update_tokens(owner_id, tokens)
            logger.info("belo_token_refreshed", owner_id=str(owner_id))
            return tokens.access_token

    async def _usable_connection(self, owner_id: UUID) -> StoredConnection:
        connection = await self._repository.get_connection(owner_id)
        if connection is None or connection.status is not BeloConnectionStatus.CONNECTED:
            raise BeloReconnectRequiredError(str(owner_id))
        return connection

    async def _give_up(self, owner_id: UUID, reason: str) -> NoReturn:
        await self._repository.mark_needs_reconnect(owner_id)
        logger.warning("belo_needs_reconnect", owner_id=str(owner_id), reason=reason)
        raise BeloReconnectRequiredError(reason)

    async def _auth_server(self) -> BeloAuthServer:
        if self._server is None:
            self._server = await self._oauth.discover()
        return self._server


def _expires_soon(tokens: BeloTokens) -> bool:
    if tokens.expires_at is None:
        return False
    return tokens.expires_at - datetime.now(UTC) <= REFRESH_MARGIN
