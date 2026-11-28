import base64
import hashlib
import json
from dataclasses import dataclass, field
from urllib.parse import parse_qs

import httpx

MCP_URL = "https://belo.test/mcp"
ISSUER = "https://belo.test"
AUTHORIZE_URL = f"{ISSUER}/oauth/authorize"
TOKEN_URL = f"{ISSUER}/oauth/token"
REGISTER_URL = f"{ISSUER}/oauth/register"
REVOKE_URL = f"{ISSUER}/oauth/revoke"
SCOPES = ["read", "operate"]


@dataclass
class FakeBeloOAuthServer:
    """In-memory stand-in for Belo's OAuth endpoints, served through httpx.MockTransport."""

    granted_scope: str = "read operate"
    reject_tokens: bool = False
    rotate_refresh_token: bool = True
    registrations: int = 0
    code_challenges: dict[str, str] = field(default_factory=dict)
    token_requests: list[dict[str, str]] = field(default_factory=list)
    revoked: list[str] = field(default_factory=list)
    _issued: int = 0

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def issue_code(self, challenge: str) -> str:
        code = f"code-{len(self.code_challenges)}"
        self.code_challenges[code] = challenge
        return code

    def _handle(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url).split("?")[0]
        if url == MCP_URL:
            return httpx.Response(
                401,
                headers={
                    "WWW-Authenticate": 'Bearer resource_metadata="'
                    f'{ISSUER}/.well-known/oauth-protected-resource/mcp"'
                },
            )
        if url == f"{ISSUER}/.well-known/oauth-protected-resource/mcp":
            return httpx.Response(
                200,
                json={
                    "resource": MCP_URL,
                    "authorization_servers": [ISSUER],
                    "scopes_supported": SCOPES,
                },
            )
        if url == f"{ISSUER}/.well-known/oauth-authorization-server":
            return httpx.Response(
                200,
                json={
                    "issuer": ISSUER,
                    "authorization_endpoint": AUTHORIZE_URL,
                    "token_endpoint": TOKEN_URL,
                    "registration_endpoint": REGISTER_URL,
                    "revocation_endpoint": REVOKE_URL,
                    "scopes_supported": SCOPES,
                    "code_challenge_methods_supported": ["S256"],
                },
            )
        if url == REGISTER_URL:
            return self._register(request)
        if url == TOKEN_URL:
            return self._token(request)
        if url == REVOKE_URL:
            self.revoked.append(_form(request)["token"])
            return httpx.Response(200)
        return httpx.Response(404)

    def _register(self, request: httpx.Request) -> httpx.Response:
        self.registrations += 1
        body = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                **body,
                "client_id": f"client-{self.registrations}",
                "token_endpoint_auth_method": "none",
            },
        )

    def _token(self, request: httpx.Request) -> httpx.Response:
        form = _form(request)
        self.token_requests.append(form)
        if self.reject_tokens:
            return httpx.Response(400, json={"error": "invalid_grant"})
        if form["grant_type"] == "authorization_code":
            challenge = self.code_challenges.get(form["code"])
            if challenge is None or challenge != _s256(form["code_verifier"]):
                return httpx.Response(400, json={"error": "invalid_grant"})
        self._issued += 1
        payload = {
            "access_token": f"access-{self._issued}",
            "token_type": "Bearer",
            "expires_in": 900,
            "scope": self.granted_scope,
        }
        if form["grant_type"] == "authorization_code" or self.rotate_refresh_token:
            payload["refresh_token"] = f"refresh-{self._issued}"
        return httpx.Response(200, json=payload)


def _form(request: httpx.Request) -> dict[str, str]:
    return {key: values[0] for key, values in parse_qs(request.content.decode()).items()}


def _s256(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")
