import asyncio
from dataclasses import dataclass
from enum import StrEnum

from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain.agents.middleware.tool_call_limit import ToolCallLimitExceededError
from langgraph.errors import GraphRecursionError

from contracts.agent import RunPurpose


class AgentLimit(StrEnum):
    TIME = "time"
    TOOL_CALLS = "tool_calls"
    MODEL_CALLS = "model_calls"


@dataclass(frozen=True)
class AgentRunLimits:
    run_timeout_s: float
    max_tool_calls: int
    max_model_calls: int


PURPOSE_LIMITS = {
    RunPurpose.RESEARCH: AgentRunLimits(run_timeout_s=240, max_tool_calls=20, max_model_calls=20),
    RunPurpose.BILL_ORDER: AgentRunLimits(run_timeout_s=120, max_tool_calls=12, max_model_calls=12),
}


def limits_for(purpose: RunPurpose, chat_limits: AgentRunLimits) -> AgentRunLimits:
    """A chat run keeps the configured limits. A calendar run has fixed limits."""
    return PURPOSE_LIMITS.get(purpose, chat_limits)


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
