import warnings
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import fastmcp
import httpx2
from langchain_core._api import LangChainBetaWarning
from langchain_core.tools import BaseTool

from contracts.belo import BeloToolKind
from core.logging_config import get_logger
from modules.belo_gateway.catalog import classify
from modules.belo_gateway.token_auth import BeloTokenAuth
from modules.belo_gateway.tokens import BeloTokenSource

with warnings.catch_warnings():
    warnings.simplefilter("ignore", LangChainBetaWarning)
    from langchain.mcp import MCPAdapter

logger = get_logger(__name__)

type McpClientFactory = Callable[[httpx2.Auth], fastmcp.Client[Any]]


@dataclass(frozen=True)
class BeloToolset:
    read: list[BaseTool] = field(default_factory=list)
    money: list[BaseTool] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


def http_client_factory(mcp_url: str) -> McpClientFactory:
    def build(auth: httpx2.Auth) -> fastmcp.Client[Any]:
        return fastmcp.Client(mcp_url, auth=auth)

    return build


class BeloSessions:
    """Opens one MCP connection per agent run, signed with that user's Belo token."""

    def __init__(self, tokens: BeloTokenSource, client_factory: McpClientFactory) -> None:
        self._tokens = tokens
        self._client_factory = client_factory

    @asynccontextmanager
    async def open(self, owner_id: UUID) -> AsyncIterator[BeloToolset]:
        await self._tokens.access_token(owner_id)
        client = self._client_factory(BeloTokenAuth(owner_id, self._tokens))
        async with MCPAdapter(client) as adapter:
            tools = await adapter.list_tools()
            toolset = _split(tools)
            if toolset.unknown:
                logger.warning(
                    "belo_unclassified_tools_hidden", owner_id=str(owner_id), tools=toolset.unknown
                )
            yield toolset


def _split(tools: list[BaseTool]) -> BeloToolset:
    toolset = BeloToolset()
    for tool in tools:
        kind = classify(tool)
        if kind is BeloToolKind.READ:
            toolset.read.append(tool)
        elif kind is BeloToolKind.MONEY:
            toolset.money.append(tool)
        else:
            toolset.unknown.append(tool.name)
    return toolset
