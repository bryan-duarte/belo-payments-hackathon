import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from mcp.client.auth.utils import (
    build_oauth_authorization_server_metadata_discovery_urls,
    build_protected_resource_metadata_discovery_urls,
    extract_resource_metadata_from_www_auth,
)
from mcp.shared.auth import (
    OAuthClientInformationFull,
    OAuthClientMetadata,
    OAuthMetadata,
    OAuthToken,
    ProtectedResourceMetadata,
)
from pydantic import AnyUrl, ValidationError

from contracts.belo import BeloTokens
from modules.belo_gateway.errors import BeloTokenRequestError, BeloUnavailableError

PKCE_METHOD = "S256"
PKCE_VERIFIER_BYTES = 48
STATE_BYTES = 32
GRANT_TYPES = ["authorization_code", "refresh_token"]
PUBLIC_CLIENT_AUTH = "none"
SECRET_POST_AUTH = "client_secret_post"
SECRET_BASIC_AUTH = "client_secret_basic"


@dataclass(frozen=True)
class BeloAuthServer:
    resource: str
    metadata: OAuthMetadata
    scopes: list[str]

    @property
    def issuer(self) -> str:
        return str(self.metadata.issuer).rstrip("/")


@dataclass(frozen=True)
class BeloClientRegistration:
    client_id: str
    client_secret: str | None
    token_endpoint_auth_method: str
    redirect_uri: str


@dataclass(frozen=True)
class PkcePair:
    verifier: str
    challenge: str


def new_pkce_pair() -> PkcePair:
    verifier = secrets.token_urlsafe(PKCE_VERIFIER_BYTES)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    return PkcePair(verifier=verifier, challenge=challenge)


def new_state() -> str:
    return secrets.token_urlsafe(STATE_BYTES)


class BeloOAuth:
    """Server-side OAuth 2.1 client for the Belo MCP server: discovery, DCR, PKCE, tokens.

    Each call opens its own short-lived httpx client so tests can inject a MockTransport.
    """

    def __init__(
        self,
        mcp_url: str,
        timeout_s: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._mcp_url = mcp_url
        self._timeout_s = timeout_s
        self._transport = transport

    async def discover(self) -> BeloAuthServer:
        async with self._http() as http:
            resource_metadata = await self._protected_resource_metadata(http)
            auth_server_url = (
                str(resource_metadata.authorization_servers[0]) if resource_metadata else None
            )
            metadata = await self._first_valid(
                http,
                build_oauth_authorization_server_metadata_discovery_urls(
                    auth_server_url, self._mcp_url
                ),
                OAuthMetadata,
            )
        if metadata is None:
            raise BeloUnavailableError("Belo authorization server metadata not found")
        resource = str(resource_metadata.resource) if resource_metadata else self._mcp_url
        scopes = (resource_metadata.scopes_supported if resource_metadata else None) or (
            metadata.scopes_supported or []
        )
        return BeloAuthServer(resource=resource, metadata=metadata, scopes=list(scopes))

    async def register(
        self, server: BeloAuthServer, redirect_uri: str, client_name: str
    ) -> BeloClientRegistration:
        if server.metadata.registration_endpoint is None:
            raise BeloUnavailableError("Belo does not offer dynamic client registration")
        client_metadata = OAuthClientMetadata(
            redirect_uris=[AnyUrl(redirect_uri)],
            token_endpoint_auth_method=PUBLIC_CLIENT_AUTH,
            grant_types=GRANT_TYPES,
            response_types=["code"],
            client_name=client_name,
            scope=" ".join(server.scopes) or None,
            application_type="web",
        )
        body = client_metadata.model_dump(by_alias=True, mode="json", exclude_none=True)
        async with self._http() as http:
            response = await http.post(str(server.metadata.registration_endpoint), json=body)
        if response.status_code not in (httpx.codes.OK, httpx.codes.CREATED):
            raise BeloUnavailableError(f"Belo client registration failed: {response.status_code}")
        try:
            info = OAuthClientInformationFull.model_validate_json(response.content)
        except ValidationError as invalid:
            raise BeloUnavailableError("Belo client registration returned bad JSON") from invalid
        return BeloClientRegistration(
            client_id=info.client_id,
            client_secret=info.client_secret,
            token_endpoint_auth_method=info.token_endpoint_auth_method or PUBLIC_CLIENT_AUTH,
            redirect_uri=redirect_uri,
        )

    def authorize_url(
        self,
        server: BeloAuthServer,
        client: BeloClientRegistration,
        state: str,
        pkce: PkcePair,
        scopes: list[str],
    ) -> str:
        params = {
            "response_type": "code",
            "client_id": client.client_id,
            "redirect_uri": client.redirect_uri,
            "state": state,
            "code_challenge": pkce.challenge,
            "code_challenge_method": PKCE_METHOD,
            "resource": server.resource,
        }
        if scopes:
            params["scope"] = " ".join(scopes)
        return f"{server.metadata.authorization_endpoint}?{urlencode(params)}"

    async def exchange_code(
        self,
        server: BeloAuthServer,
        client: BeloClientRegistration,
        code: str,
        code_verifier: str,
    ) -> BeloTokens:
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": client.redirect_uri,
            "code_verifier": code_verifier,
            "resource": server.resource,
        }
        return await self._token_request(server, client, form, previous_refresh_token=None)

    async def refresh(
        self, server: BeloAuthServer, client: BeloClientRegistration, refresh_token: str
    ) -> BeloTokens:
        form = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "resource": server.resource,
        }
        return await self._token_request(server, client, form, previous_refresh_token=refresh_token)

    async def revoke(
        self, server: BeloAuthServer, client: BeloClientRegistration, token: str
    ) -> bool:
        if server.metadata.revocation_endpoint is None:
            return False
        form, auth = _client_auth({"token": token}, client)
        async with self._http() as http:
            response = await http.post(
                str(server.metadata.revocation_endpoint), data=form, auth=auth
            )
        return response.status_code == httpx.codes.OK

    async def _token_request(
        self,
        server: BeloAuthServer,
        client: BeloClientRegistration,
        form: dict[str, str],
        previous_refresh_token: str | None,
    ) -> BeloTokens:
        form, auth = _client_auth(form, client)
        async with self._http() as http:
            response = await http.post(str(server.metadata.token_endpoint), data=form, auth=auth)
        if response.status_code != httpx.codes.OK:
            raise BeloTokenRequestError(_oauth_error(response))
        try:
            token = OAuthToken.model_validate_json(response.content)
        except ValidationError as invalid:
            raise BeloTokenRequestError("invalid_token_response") from invalid
        return _to_tokens(token, previous_refresh_token)

    async def _protected_resource_metadata(
        self, http: httpx.AsyncClient
    ) -> ProtectedResourceMetadata | None:
        www_auth_url: str | None = None
        try:
            probe = await http.get(self._mcp_url)
            if probe.status_code == httpx.codes.UNAUTHORIZED:
                www_auth_url = extract_resource_metadata_from_www_auth(probe)
        except httpx.HTTPError:
            www_auth_url = None
        return await self._first_valid(
            http,
            build_protected_resource_metadata_discovery_urls(www_auth_url, self._mcp_url),
            ProtectedResourceMetadata,
        )

    async def _first_valid[Model: (OAuthMetadata, ProtectedResourceMetadata)](
        self, http: httpx.AsyncClient, urls: list[str], model: type[Model]
    ) -> Model | None:
        for url in urls:
            try:
                response = await http.get(url)
            except httpx.HTTPError:
                continue
            if response.status_code != httpx.codes.OK:
                continue
            try:
                return model.model_validate_json(response.content)
            except ValidationError:
                continue
        return None

    def _http(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=self._timeout_s, transport=self._transport, follow_redirects=False
        )


def _client_auth(
    form: dict[str, str], client: BeloClientRegistration
) -> tuple[dict[str, str], httpx.BasicAuth | None]:
    if client.client_secret and client.token_endpoint_auth_method == SECRET_BASIC_AUTH:
        return form, httpx.BasicAuth(client.client_id, client.client_secret)
    authed_form = {**form, "client_id": client.client_id}
    if client.client_secret and client.token_endpoint_auth_method == SECRET_POST_AUTH:
        authed_form["client_secret"] = client.client_secret
    return authed_form, None


def _oauth_error(response: httpx.Response) -> str | None:
    try:
        payload = response.json()
    except ValueError:
        return None
    error = payload.get("error") if isinstance(payload, dict) else None
    return error if isinstance(error, str) else None


def _to_tokens(token: OAuthToken, previous_refresh_token: str | None) -> BeloTokens:
    expires_at = (
        datetime.now(UTC) + timedelta(seconds=token.expires_in)
        if token.expires_in is not None
        else None
    )
    return BeloTokens(
        access_token=token.access_token,
        refresh_token=token.refresh_token or previous_refresh_token,
        expires_at=expires_at,
        scopes=token.scope.split() if token.scope else [],
    )
