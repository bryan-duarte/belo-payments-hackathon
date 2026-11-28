import json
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

TITLE_PREFIX = "Title:"
URL_PREFIX = "URL:"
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
    """Same tool, but the result URLs of its output go into `seen_urls`."""
    call_tool = tool.coroutine
    if call_tool is None:
        raise ValueError(f"{tool.name} has no coroutine")

    async def call(*args: object, **kwargs: object) -> object:
        output = await call_tool(*args, **kwargs)
        seen_urls.update(source_urls(_output_text(output)))
        return output

    return tool.model_copy(update={"coroutine": call})


def _output_text(output: object) -> str:
    """The text blocks of an MCP tool output: `(content, artifact)` or the content alone."""
    content = output[0] if isinstance(output, tuple) else output
    if isinstance(content, list):
        return "\n".join(
            str(block.get("text", "")) if isinstance(block, dict) else str(block)
            for block in content
        )
    return str(content)


def source_urls(text: str) -> set[str]:
    """The `url` of each search result. URLs inside page content never count."""
    try:
        payload = json.loads(text)
    except ValueError:
        return _text_result_urls(text)
    results = payload.get("results", []) if isinstance(payload, dict) else []
    return {
        normalize_url(result["url"])
        for result in results
        if isinstance(result, dict) and isinstance(result.get("url"), str)
    }


def _text_result_urls(text: str) -> set[str]:
    """Text format: only the `URL:` line that comes right after a `Title:` line."""
    urls: set[str] = set()
    previous = ""
    for line in (line.strip() for line in text.splitlines()):
        if line.startswith(URL_PREFIX) and previous.startswith(TITLE_PREFIX):
            urls.add(normalize_url(line.removeprefix(URL_PREFIX)))
        if line:
            previous = line
    return urls


def normalize_url(url: str) -> str:
    return url.strip().rstrip(URL_TRAILING_CHARS)
