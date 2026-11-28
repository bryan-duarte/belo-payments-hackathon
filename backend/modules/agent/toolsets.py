from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from langchain_core.tools import BaseTool

from contracts.agent import RunPurpose
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import RunEventRecorder
from modules.agent.profile_tools import profile_tool
from modules.agent.state import RunState
from modules.agent.tools import BeloAgentTools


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
    profile = [profile_tool(state, deps)]
    match purpose:
        case RunPurpose.CHAT:
            yield _toolset(BeloAgentTools(state, deps, events).as_tools() + profile)
        case _:
            raise ValueError(f"no toolset for the {purpose.value} purpose")


def _toolset(tools: list[BaseTool]) -> Toolset:
    return Toolset(tools=tools, names=frozenset(tool.name for tool in tools))
