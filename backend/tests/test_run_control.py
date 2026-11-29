import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatResult

from contracts.agent import RunControlAction, RunControlCommand, RunEventType, RunStatus
from contracts.realtime import RealtimeEvent
from core.db import Checkpointers, Pools
from modules.agent import AgentRunDependencies
from modules.agent.events import control_channel, run_channel
from modules.agent.runner import run_execution
from tests.scripted_model import ScriptedChatModel, tool_turn
from tests.test_agent_flow import _dependencies, checkpointers  # noqa: F401

MODEL_DELAY_SECONDS = 0.3
EVENT_TIMEOUT_SECONDS = 10
STEER_TEXT = "Use the ARS account instead"


class SlowRecordingModel(ScriptedChatModel):
    seen_messages: list[list[BaseMessage]] = []

    async def _agenerate(
        self, messages: list[BaseMessage], *args: Any, **kwargs: Any
    ) -> ChatResult:
        self.seen_messages.append(list(messages))
        await asyncio.sleep(MODEL_DELAY_SECONDS)
        return await super()._agenerate(messages, *args, **kwargs)


def _slow_model() -> SlowRecordingModel:
    turns = [
        tool_turn(("list_accounts", {})),
        tool_turn(("get_rules", {})),
        AIMessage(content="Done."),
    ]
    return SlowRecordingModel(messages=iter(turns), seen_messages=[])


async def _start(deps: AgentRunDependencies, owner_id: UUID) -> tuple[UUID, asyncio.Task[None]]:
    run = await deps.repository.create_run(owner_id, "Check my balances")
    started = deps.realtime.subscribe(run_channel(run.id))
    task = asyncio.create_task(run_execution(run.id, owner_id, run.instruction, deps))
    async with asyncio.timeout(EVENT_TIMEOUT_SECONDS):
        async for event in started:
            if event.type == RunEventType.RUN_STARTED.value:
                break
    await started.aclose()
    return run.id, task


async def _send(deps: AgentRunDependencies, run_id: UUID, command: RunControlCommand) -> None:
    await deps.realtime.publish(
        RealtimeEvent(
            channel=control_channel(run_id),
            type=command.action.value,
            payload=command.model_dump(mode="json"),
            at=datetime.now(UTC),
        )
    )


async def test_stop_ends_a_live_run_as_stopped(
    pools: Pools,
    checkpointers: Checkpointers,  # noqa: F811
    owner_id: UUID,
) -> None:
    deps = _dependencies(pools, checkpointers, _slow_model())
    run_id, task = await _start(deps, owner_id)
    stop = RunControlCommand(action=RunControlAction.STOP, actor="@ada", message="Wrong account")
    await _send(deps, run_id, stop)
    await asyncio.wait_for(task, EVENT_TIMEOUT_SECONDS)
    run = await deps.repository.get_run(owner_id, run_id)
    events = await deps.repository.list_events(run_id)
    assert run.status is RunStatus.STOPPED
    assert run.summary == "Detenido por @ada: Wrong account"
    assert [event.type for event in events][-2:] == [
        RunEventType.RUN_STOPPED,
        RunEventType.RUN_FINISHED,
    ]


async def test_steer_reaches_the_next_model_call(
    pools: Pools,
    checkpointers: Checkpointers,  # noqa: F811
    owner_id: UUID,
) -> None:
    model = _slow_model()
    deps = _dependencies(pools, checkpointers, model)
    run_id, task = await _start(deps, owner_id)
    steer = RunControlCommand(action=RunControlAction.STEER, actor="@ada", message=STEER_TEXT)
    await _send(deps, run_id, steer)
    await asyncio.wait_for(task, EVENT_TIMEOUT_SECONDS)
    run = await deps.repository.get_run(owner_id, run_id)
    event_types = [event.type for event in await deps.repository.list_events(run_id)]
    later_calls = model.seen_messages[1:]
    assert run.status is RunStatus.COMPLETED
    assert RunEventType.STEER_APPLIED in event_types
    assert any(STEER_TEXT in str(message.content) for call in later_calls for message in call)
