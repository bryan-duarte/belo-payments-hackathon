"""Check that this machine can reach Belo's MCP server, or whether Cloudflare blocks it.

Run it inside the deployed backend container (Railway: `railway ssh` into the backend service):

    uv run --no-sync python -m scripts.check_belo_reachability

It sends one unauthenticated GET, so it needs no token and moves no money. Belo answers a
reachable caller with 401 and a WWW-Authenticate header (the start of OAuth). Cloudflare
answers a blocked caller with 403 and its own page. Exit code 0 means reachable.
"""

import argparse
import os
import sys
from dataclasses import dataclass

import httpx

DEFAULT_MCP_URL = "https://b2b.belo.app/mcp"
HTTP_TIMEOUT_S = 15
EXIT_REACHABLE = 0
EXIT_BLOCKED = 1
EXIT_UNKNOWN = 2


@dataclass(frozen=True)
class Reachability:
    exit_code: int
    message: str


def classify(response: httpx.Response) -> Reachability:
    status = response.status_code
    served_by_cloudflare = response.headers.get("server", "").lower() == "cloudflare"
    if status == 401 and response.headers.get("www-authenticate"):
        return Reachability(EXIT_REACHABLE, "reachable: Belo asked for OAuth (401)")
    if status == 403 and served_by_cloudflare:
        return Reachability(EXIT_BLOCKED, "blocked: Cloudflare refused this IP (403)")
    if status < 500 and status != 403:
        return Reachability(EXIT_REACHABLE, f"reachable: Belo answered {status}")
    server = response.headers.get("server")
    return Reachability(EXIT_UNKNOWN, f"unclear: got {status} from {server}")


def check(url: str, transport: httpx.BaseTransport | None = None) -> Reachability:
    try:
        with httpx.Client(timeout=HTTP_TIMEOUT_S, transport=transport) as http:
            return classify(http.get(url))
    except httpx.HTTPError as error:
        return Reachability(EXIT_UNKNOWN, f"unclear: {type(error).__name__}: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=os.environ.get("BELO_BELO__MCP_URL", DEFAULT_MCP_URL))
    args = parser.parse_args()
    result = check(args.url)
    print(f"{args.url}: {result.message}")
    sys.exit(result.exit_code)


if __name__ == "__main__":
    main()
