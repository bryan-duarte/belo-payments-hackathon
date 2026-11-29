import httpx

from scripts.check_belo_reachability import (
    EXIT_BLOCKED,
    EXIT_REACHABLE,
    EXIT_UNKNOWN,
    check,
)

MCP_URL = "https://belo.test/mcp"


def _answering(status: int, headers: dict[str, str]) -> httpx.MockTransport:
    return httpx.MockTransport(lambda request: httpx.Response(status, headers=headers))


def test_oauth_challenge_means_reachable() -> None:
    transport = _answering(401, {"www-authenticate": 'Bearer resource_metadata="x"'})
    assert check(MCP_URL, transport).exit_code == EXIT_REACHABLE


def test_cloudflare_403_means_blocked() -> None:
    transport = _answering(403, {"server": "cloudflare"})
    assert check(MCP_URL, transport).exit_code == EXIT_BLOCKED


def test_server_error_is_unclear() -> None:
    transport = _answering(502, {"server": "cloudflare"})
    assert check(MCP_URL, transport).exit_code == EXIT_UNKNOWN


def test_network_error_is_unclear() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    assert check(MCP_URL, httpx.MockTransport(refuse)).exit_code == EXIT_UNKNOWN
