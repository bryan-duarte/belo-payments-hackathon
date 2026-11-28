import re
import warnings
from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

import fastmcp
from fastmcp.client.transports import StreamableHttpTransport
from langchain_core._api import LangChainBetaWarning
from langchain_core.tools import BaseTool, StructuredTool

from contracts.gmail import McpEndpoint
from core.config import TavilySettings
from core.logging_config import get_logger

with warnings.catch_warnings():
    warnings.simplefilter("ignore", LangChainBetaWarning)
    from langchain.mcp import MCPAdapter

logger = get_logger(__name__)

type McpClientFactory = Callable[[McpEndpoint], fastmcp.Client[Any]]

HTTPS_URL = re.compile(r"https://[^\s\"'<>\\)\]]+")
URL_TRAILING_CHARS = ".,;:"


def http_mcp_client(endpoint: McpEndpoint) -> fastmcp.Client[Any]:
    return fastmcp.Client(StreamableHttpTransport(endpoint.url, headers=endpoint.headers))


def tavily_endpoint(settings: TavilySettings) -> McpEndpoint | None:
    if settings.api_key is None:
        logger.warning("tavily_key_missing")
        return None
    bearer = f"Bearer {settings.api_key.get_secret_value()}"
    return McpEndpoint(url=settings.mcp_url, headers={"Authorization": bearer})


@asynccontextmanager
async def open_mcp_tools(
    endpoints: list[McpEndpoint], client_factory: McpClientFactory
) -> AsyncIterator[list[BaseTool]]:
    """Open each server for the whole run. A server that fails to open is skipped."""
    tools: list[BaseTool] = []
    async with AsyncExitStack() as stack:
        for endpoint in endpoints:
            try:
                adapter = await stack.enter_async_context(MCPAdapter(client_factory(endpoint)))
                tools.extend(await adapter.list_tools())
            except Exception:
                logger.warning("mcp_server_skipped", url=endpoint.url, exc_info=True)
        yield tools


def track_source_urls(tool: StructuredTool, seen_urls: set[str]) -> StructuredTool:
    """Same tool, but every https URL in its output goes into `seen_urls`."""
    call_tool = tool.coroutine
    if call_tool is None:
        raise ValueError(f"{tool.name} has no coroutine")

    async def call(*args: object, **kwargs: object) -> object:
        output = await call_tool(*args, **kwargs)
        seen_urls.update(source_urls(str(output)))
        return output

    return tool.model_copy(update={"coroutine": call})


def source_urls(text: str) -> set[str]:
    return {normalize_url(url) for url in HTTPS_URL.findall(text)}


def normalize_url(url: str) -> str:
    return url.strip().rstrip(URL_TRAILING_CHARS)
