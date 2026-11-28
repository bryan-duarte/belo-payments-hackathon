"""Dump Belo's OAuth metadata and MCP tool catalog, for planning the agent's Belo tools.

Run it on a developer machine (Cloudflare blocks cloud sandboxes):

    cd backend && uv run python -m scripts.belo_probe

It opens Belo's login in your browser. On the permissions screen, tick BOTH
"Consultar" and "Operar" so every tool is listed. Nothing is called except
`list_tools`, so no money moves. No token is written to the output.
"""

import argparse
import asyncio
import json
import warnings
from pathlib import Path
from typing import Any

import fastmcp
import httpx
from langchain_core._api import LangChainBetaWarning
from mcp.client.auth.utils import (
    build_oauth_authorization_server_metadata_discovery_urls,
    build_protected_resource_metadata_discovery_urls,
)

warnings.filterwarnings("ignore", category=LangChainBetaWarning)

from langchain.mcp import MCPAdapter  # noqa: E402

DEFAULT_MCP_URL = "https://b2b.belo.app/mcp"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / (
    "docs/plans/1878bj-belo-mcp-connect-281126/belo-tools.json"
)
HTTP_TIMEOUT_S = 15


async def fetch_metadata(mcp_url: str) -> dict[str, Any]:
    found: dict[str, Any] = {}
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_S) as http:
        probe = await http.get(mcp_url)
        found["mcp_unauthenticated"] = {
            "status": probe.status_code,
            "www_authenticate": probe.headers.get("www-authenticate"),
        }
        for url in build_protected_resource_metadata_discovery_urls(None, mcp_url):
            found[url] = await _get_json(http, url)
        auth_servers = next(
            (
                value.get("authorization_servers")
                for value in found.values()
                if isinstance(value, dict) and value.get("authorization_servers")
            ),
            None,
        )
        auth_server = auth_servers[0] if auth_servers else None
        for url in build_oauth_authorization_server_metadata_discovery_urls(auth_server, mcp_url):
            found[url] = await _get_json(http, url)
    return found


async def fetch_tools(mcp_url: str, use_oauth: bool) -> list[dict[str, Any]]:
    client = fastmcp.Client(mcp_url, auth="oauth" if use_oauth else None)
    async with MCPAdapter(client) as adapter:
        tools = await adapter.list_tools(cache_mode="bypass")
        server_info = adapter.client.server_info
    print(f"server: {server_info}")
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.args_schema
            if isinstance(tool.args_schema, dict)
            else tool.args_schema.model_json_schema(),
            "mcp": (tool.metadata or {}).get("mcp"),
        }
        for tool in tools
    ]


async def _get_json(http: httpx.AsyncClient, url: str) -> Any:
    try:
        response = await http.get(url)
    except httpx.HTTPError as error:
        return {"error": repr(error)}
    try:
        return response.json()
    except ValueError:
        return {"status": response.status_code, "body": response.text[:300]}


async def probe(mcp_url: str, use_oauth: bool) -> dict[str, Any]:
    metadata = await fetch_metadata(mcp_url)
    print(json.dumps(metadata, indent=2, default=str))
    tools = await fetch_tools(mcp_url, use_oauth)
    for tool in tools:
        annotations = ((tool["mcp"] or {}).get("tool") or {}).get("annotations")
        print(f"- {tool['name']}: {annotations}")
    return {"mcp_url": mcp_url, "metadata": metadata, "tools": tools}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_MCP_URL)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--no-auth", action="store_true", help="for a local test server")
    arguments = parser.parse_args()
    report = asyncio.run(probe(arguments.url, use_oauth=not arguments.no_auth))
    arguments.out.write_text(json.dumps(report, indent=2, default=str))
    print(f"\n{len(report['tools'])} tools written to {arguments.out}")
