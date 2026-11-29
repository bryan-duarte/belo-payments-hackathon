import json
from time import monotonic

from deepagents import (
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    create_deep_agent,
    register_harness_profile,
)
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    TodoListMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.runnables.schema import StreamEvent
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from core.agents import message_text, thread_config
from modules.agent.events import RunEventRecorder, ThinkingBuffer
from modules.agent.limits import AgentRunLimits
from modules.agent.state import RunState
from modules.agent.steering import SteeringMiddleware

BELO_AGENT_GRAPH_NAME = "belo_agent"
BELO_MODEL_PROVIDER = "anthropic"
LIMIT_EXIT_BEHAVIOR = "error"
WRITE_TODOS_TOOL = "write_todos"
GRAPH_STEPS_PER_MODEL_CALL = 8
STREAM_EVENTS_VERSION = "v2"
AGENT_MODEL_NODE = "model"
MILLISECONDS_PER_SECOND = 1000
UNKNOWN_MODEL_NAME = "unknown"
TOOL_ERROR_EVENT = "on_tool_error"
TOOL_END_EVENTS = frozenset({"on_tool_end", TOOL_ERROR_EVENT})
TOOL_ERROR_KEY = "error"
INSTRUCTION_CLOSING_TAG = "</instruction>"
FILESYSTEM_TOOL_NAMES = frozenset(
    {"ls", "read_file", "write_file", "edit_file", "delete", "glob", "grep", "execute"}
)

register_harness_profile(
    BELO_MODEL_PROVIDER,
    HarnessProfile(
        excluded_tools=FILESYSTEM_TOOL_NAMES,
        general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False),
    ),
)


def build_belo_agent(
    model: BaseChatModel,
    tools: list[BaseTool],
    system_prompt: str,
    checkpointer: BaseCheckpointSaver | None,
    limits: AgentRunLimits,
    steering: SteeringMiddleware | None = None,
) -> CompiledStateGraph:
    extra_middleware = [steering] if steering is not None else []
    return create_deep_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        middleware=[
            TodoListMiddleware(),
            ToolCallLimitMiddleware(
                run_limit=limits.max_tool_calls, exit_behavior=LIMIT_EXIT_BEHAVIOR
            ),
            ModelCallLimitMiddleware(
                run_limit=limits.max_model_calls, exit_behavior=LIMIT_EXIT_BEHAVIOR
            ),
            *extra_middleware,
        ],
        checkpointer=checkpointer,
        name=BELO_AGENT_GRAPH_NAME,
    )


def agent_recursion_limit(limits: AgentRunLimits) -> int:
    return limits.max_model_calls * GRAPH_STEPS_PER_MODEL_CALL


def instruction_message(instruction: str) -> str:
    neutralized_instruction = instruction.replace(INSTRUCTION_CLOSING_TAG, "")
    return f"<instruction>{neutralized_instruction}</instruction>"


async def stream_agent(
    agent: CompiledStateGraph,
    state: RunState,
    events: RunEventRecorder,
    limits: AgentRunLimits,
    tool_names: frozenset[str],
) -> str:
    thinking = ThinkingBuffer(events)
    tool_started_at: dict[str, float] = {}
    model_started_at: dict[str, float] = {}
    final_text = ""
    config = {"recursion_limit": agent_recursion_limit(limits), **thread_config(state.run_id)}
    agent_input = {"messages": [HumanMessage(content=instruction_message(state.instruction))]}
    async for event in agent.astream_events(agent_input, config, version=STREAM_EVENTS_VERSION):
        event_kind, event_name = event["event"], event["name"]
        is_agent_model_event = event["metadata"].get("langgraph_node") == AGENT_MODEL_NODE
        if event_kind == "on_chat_model_start":
            model_started_at[event["run_id"]] = monotonic()
        elif event_kind == "on_chat_model_stream" and is_agent_model_event:
            await thinking.add(_chunk_text(event["data"]["chunk"]))
        elif event_kind == "on_chat_model_end":
            await _record_model_call(event, events, model_started_at.pop(event["run_id"], None))
            if is_agent_model_event:
                final_text = _final_reply_text(event) or final_text
        elif event_kind == "on_tool_start" and event_name == WRITE_TODOS_TOOL:
            await thinking.flush()
            await events.todos(event["data"]["input"].get("todos", []))
        elif event_kind == "on_tool_start" and event_name in tool_names:
            await thinking.flush()
            tool_started_at[event["run_id"]] = monotonic()
            await events.tool_started(event_name, call_id=event["run_id"])
        elif event_kind in TOOL_END_EVENTS and event_name in tool_names:
            await _record_tool_end(event, events, tool_started_at.pop(event["run_id"], None))
    await thinking.flush()
    if final_text:
        await events.agent_summary(final_text)
    return final_text


async def _record_model_call(
    event: StreamEvent, events: RunEventRecorder, started_at: float | None
) -> None:
    usage = getattr(event["data"].get("output"), "usage_metadata", None) or {}
    await events.llm_call(
        model=event["metadata"].get("ls_model_name", UNKNOWN_MODEL_NAME),
        input_tokens=usage.get("input_tokens", 0),
        output_tokens=usage.get("output_tokens", 0),
        duration_ms=_elapsed_ms(started_at),
    )


async def _record_tool_end(
    event: StreamEvent, events: RunEventRecorder, started_at: float | None
) -> None:
    output_text = _tool_output_text(event)
    tool_succeeded = event["event"] != TOOL_ERROR_EVENT and not _reports_error(output_text)
    await events.tool_finished(
        event["name"],
        call_id=event["run_id"],
        output_text=output_text,
        ok=tool_succeeded,
        duration_ms=_elapsed_ms(started_at),
    )


def _elapsed_ms(started_at: float | None) -> int:
    if started_at is None:
        return 0
    return round((monotonic() - started_at) * MILLISECONDS_PER_SECOND)


def _tool_output_text(event: StreamEvent) -> str:
    if event["event"] == TOOL_ERROR_EVENT:
        return str(event["data"].get("error"))
    output = event["data"].get("output")
    if isinstance(output, ToolMessage):
        return message_text(output.content)
    return str(output)


def _chunk_text(chunk: object) -> str:
    if not isinstance(chunk, AIMessageChunk):
        return ""
    return message_text(chunk.content)


def _final_reply_text(event: StreamEvent) -> str:
    reply = event["data"].get("output")
    is_final_reply = isinstance(reply, AIMessage) and not reply.tool_calls
    if not is_final_reply:
        return ""
    return message_text(reply.content).strip()


def _reports_error(output_text: str) -> bool:
    """A tool fails when its JSON result has a top-level "error" value.

    A nested field named "error", like a statement's read error set to null, is data.
    """
    try:
        result = json.loads(output_text)
    except ValueError:
        return False
    return isinstance(result, dict) and bool(result.get(TOOL_ERROR_KEY))
