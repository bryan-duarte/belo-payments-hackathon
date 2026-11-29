from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from langchain_core.tools import BaseTool, StructuredTool

from contracts.agent import RunPurpose
from contracts.gmail import McpEndpoint
from core.logging_config import get_logger
from modules.agent.bill_tools import BillOrderTools
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import RunEventRecorder
from modules.agent.history_tools import HistoryTools
from modules.agent.mcp_tools import open_mcp_tools, tavily_endpoint, track_source_urls
from modules.agent.profile_tools import profile_tool
from modules.agent.research_tools import findings_tool
from modules.agent.state import RunState
from modules.agent.tools import BeloAgentTools

logger = get_logger(__name__)

SEARCH_TOOL = "tavily_search"
TAVILY_TOOL_PREFIX = "tavily_"


@dataclass(frozen=True)
class Toolset:
    tools: list[BaseTool]
    names: frozenset[str]


@asynccontextmanager
async def toolset_for(
    purpose: RunPurpose,
    state: RunState,
    deps: AgentRunDependencies,
    events: RunEventRecorder,
) -> AsyncIterator[Toolset]:
    """The tools of one run. Remote tools stay open until the run ends."""
    profile = [profile_tool(state, deps), *HistoryTools(state, deps).as_tools()]
    match purpose:
        case RunPurpose.CHAT:
            yield _toolset(BeloAgentTools(state, deps, events).as_tools() + profile)
        case RunPurpose.RESEARCH:
            endpoints = await _research_endpoints(state, deps)
            async with open_mcp_tools(endpoints, deps.mcp_client) as remote:
                searched = [_tracked(tool, state) for tool in remote if _is_allowed(tool)]
                yield _toolset(profile + [findings_tool(state, deps, events)] + searched)
        case RunPurpose.BILL_ORDER:
            yield _toolset(profile + BillOrderTools(state, deps, events).as_tools())


async def _research_endpoints(state: RunState, deps: AgentRunDependencies) -> list[McpEndpoint]:
    endpoints = [endpoint for endpoint in [tavily_endpoint(deps.tavily)] if endpoint]
    try:
        endpoints.append(await deps.gmail.mcp_session(state.owner_id))
    except Exception as gmail_error:
        reason = type(gmail_error).__name__
        logger.warning("research_gmail_skipped", run_id=str(state.run_id), reason=reason)
    return endpoints


def _is_allowed(tool: BaseTool) -> bool:
    """Search only. Extract, crawl and map fetch any URL, a path out for the user's mail."""
    return tool.name == SEARCH_TOOL or not tool.name.startswith(TAVILY_TOOL_PREFIX)


def _tracked(tool: BaseTool, state: RunState) -> BaseTool:
    if tool.name == SEARCH_TOOL and isinstance(tool, StructuredTool):
        return track_source_urls(tool, state.seen_urls)
    return tool


def _toolset(tools: list[BaseTool]) -> Toolset:
    return Toolset(tools=tools, names=frozenset(tool.name for tool in tools))
