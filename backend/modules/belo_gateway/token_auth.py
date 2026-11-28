from collections.abc import AsyncGenerator
from uuid import UUID

import httpx2

from modules.belo_gateway.errors import BeloReconnectRequiredError
from modules.belo_gateway.tokens import BeloTokenSource

BEARER_PREFIX = "Bearer "


class BeloTokenAuth(httpx2.Auth):
    """Signs every MCP request with the user's Belo token; refreshes once on a 401."""

    def __init__(self, owner_id: UUID, tokens: BeloTokenSource) -> None:
        self._owner_id = owner_id
        self._tokens = tokens

    async def async_auth_flow(
        self, request: httpx2.Request
    ) -> AsyncGenerator[httpx2.Request, httpx2.Response]:
        access_token = await self._tokens.access_token(self._owner_id)
        request.headers["Authorization"] = BEARER_PREFIX + access_token
        response = yield request
        if response.status_code != httpx2.codes.UNAUTHORIZED:
            return
        access_token = await self._tokens.refresh_rejected(self._owner_id, access_token)
        request.headers["Authorization"] = BEARER_PREFIX + access_token
        retried = yield request
        if retried.status_code == httpx2.codes.UNAUTHORIZED:
            raise BeloReconnectRequiredError("belo rejected a freshly refreshed token")

    def sync_auth_flow(self, request: httpx2.Request):  # type: ignore[override]
        raise NotImplementedError("BeloTokenAuth only supports async clients")
