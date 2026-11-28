import asyncio
from dataclasses import dataclass
from enum import StrEnum

from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain.agents.middleware.tool_call_limit import ToolCallLimitExceededError
from langgraph.errors import GraphRecursionError


class AgentLimit(StrEnum):
    TIME = "time"
    TOOL_CALLS = "tool_calls"
    MODEL_CALLS = "model_calls"


@dataclass(frozen=True)
class AgentRunLimits:
    run_timeout_s: float
    max_tool_calls: int
    max_model_calls: int


@dataclass(frozen=True)
class AgentLimitHit:
    limit: AgentLimit
    threshold: float


LIMIT_UNITS = {
    AgentLimit.TIME: "seconds",
    AgentLimit.TOOL_CALLS: "tool calls",
    AgentLimit.MODEL_CALLS: "model calls",
}


def limit_hit_for(
    error: BaseException, run_deadline: asyncio.Timeout, limits: AgentRunLimits
) -> AgentLimitHit | None:
    is_run_timeout = isinstance(error, TimeoutError) and run_deadline.expired()
    if is_run_timeout:
        return AgentLimitHit(AgentLimit.TIME, limits.run_timeout_s)
    if isinstance(error, ToolCallLimitExceededError):
        return AgentLimitHit(AgentLimit.TOOL_CALLS, limits.max_tool_calls)
    if isinstance(error, ModelCallLimitExceededError | GraphRecursionError):
        return AgentLimitHit(AgentLimit.MODEL_CALLS, limits.max_model_calls)
    return None


def limit_explanation(hit: AgentLimitHit) -> str:
    return (
        f"The agent stopped at its safety limit of {hit.threshold:g} {LIMIT_UNITS[hit.limit]} "
        "before it finished. No money moved unless an operation above says so."
    )
