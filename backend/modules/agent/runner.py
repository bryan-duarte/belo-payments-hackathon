import asyncio
from datetime import date
from uuid import UUID

from contracts.agent import RunPurpose, RunStatus
from contracts.events import DomainEvent, DomainEventType
from contracts.memory import MemoryRecord, RunMemoryInput
from contracts.payments import OperationStatus
from contracts.prompts import PromptId
from core.logging_config import get_logger
from modules.agent.agent import build_belo_agent, stream_agent
from modules.agent.control import follow_run_controls
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import RunEventRecorder, control_channel
from modules.agent.limits import (
    AgentLimitHit,
    AgentRunLimits,
    limit_explanation,
    limit_hit_for,
    limits_for,
)
from modules.agent.state import RunState, StopRequest
from modules.agent.steering import SteeringMiddleware
from modules.agent.toolsets import toolset_for

logger = get_logger(__name__)

FAILED_SUMMARY = "El agente no pudo terminar esta solicitud."
NO_REPLY_SUMMARY = "El agente terminó sin un resumen."
FINISHED_EVENT_TYPES = {
    RunStatus.COMPLETED: DomainEventType.RUN_COMPLETED,
    RunStatus.FAILED: DomainEventType.RUN_FAILED,
    RunStatus.STOPPED: DomainEventType.RUN_STOPPED,
}
PROMPT_BY_PURPOSE = {
    RunPurpose.CHAT: PromptId.BELO_AGENT,
    RunPurpose.RESEARCH: PromptId.RESEARCH_AGENT,
    RunPurpose.BILL_ORDER: PromptId.BILL_ORDER_AGENT,
}


async def run_execution(
    run_id: UUID,
    owner_id: UUID,
    instruction: str,
    deps: AgentRunDependencies,
    purpose: RunPurpose = RunPurpose.CHAT,
    calendar_item_id: UUID | None = None,
) -> None:
    state = RunState(
        owner_id=owner_id,
        run_id=run_id,
        instruction=instruction,
        purpose=purpose,
        calendar_item_id=calendar_item_id,
    )
    events = RunEventRecorder(run_id, deps.repository, deps.realtime)
    controls = deps.realtime.subscribe(control_channel(run_id))
    run_task = asyncio.current_task()
    control_task = asyncio.create_task(follow_run_controls(controls, state, run_task))
    try:
        await _execute(state, events, deps)
    except asyncio.CancelledError:
        if state.stop_request is None:
            raise
        run_task.uncancel()
        await _finalize_stopped(state, events, deps, state.stop_request)
    finally:
        control_task.cancel()
        await asyncio.gather(control_task, return_exceptions=True)
        await controls.aclose()


async def _execute(state: RunState, events: RunEventRecorder, deps: AgentRunDependencies) -> None:
    run_id, instruction = state.run_id, state.instruction
    limits = limits_for(state.purpose, deps.limits)
    run_deadline = asyncio.timeout(limits.run_timeout_s)
    try:
        await deps.repository.mark_running(run_id)
        await events.run_started(instruction)
        await deps.events.publish(
            _run_event(
                state, DomainEventType.RUN_STARTED, instruction, {"instruction": instruction}
            )
        )
        async with run_deadline:
            summary = await _run_agent(state, events, deps, limits)
    except asyncio.CancelledError:
        if state.stop_request is not None:
            raise
        cancelled_summary = _failure_summary(state, None)
        await asyncio.shield(
            _finalize(state, events, deps, RunStatus.FAILED, cancelled_summary, None)
        )
        raise
    except Exception as agent_error:
        limit_hit = limit_hit_for(agent_error, run_deadline, limits)
        if limit_hit is None:
            logger.exception("agent_run_failed", run_id=str(run_id))
        else:
            await events.limit_exceeded(limit_hit.limit.value, limit_hit.threshold)
        failure_summary = _failure_summary(state, limit_hit)
        await _finalize(state, events, deps, RunStatus.FAILED, failure_summary, limit_hit)
        return
    completed_summary = summary or _operation_summary(state)
    await _finalize(state, events, deps, RunStatus.COMPLETED, completed_summary, None)
    _remember_run(state, deps, completed_summary)


async def _run_agent(
    state: RunState, events: RunEventRecorder, deps: AgentRunDependencies, limits: AgentRunLimits
) -> str:
    memories = await _recall(state, deps)
    if memories:
        await events.memories_recalled(memories)
    async with toolset_for(state.purpose, state, deps, events) as toolset:
        agent = build_belo_agent(
            model=deps.llm.model("agent"),
            tools=toolset.tools,
            system_prompt=deps.prompts.get_text_prompt(
                PROMPT_BY_PURPOSE[state.purpose], today=date.today(), memories=memories
            ),
            checkpointer=deps.checkpointer,
            limits=limits,
            steering=SteeringMiddleware(state.steering, on_applied=events.steer_applied),
        )
        return await stream_agent(agent, state, events, limits, toolset.names)


async def _recall(state: RunState, deps: AgentRunDependencies) -> list[MemoryRecord]:
    try:
        return await deps.memory.recall(state.owner_id, None, state.instruction)
    except Exception:
        logger.exception("memory_recall_failed", run_id=str(state.run_id))
        return []


def _remember_run(state: RunState, deps: AgentRunDependencies, summary: str) -> None:
    operation = state.operation
    outcome = summary
    if operation is not None:
        outcome = f"{operation.decisions[-1].explanation}\nResumen del asistente: {summary}"
    try:
        deps.memory.remember_run_later(
            RunMemoryInput(
                owner_id=state.owner_id,
                run_id=state.run_id,
                instruction=state.instruction,
                outcome=outcome,
                counterparty=operation.request.counterparty if operation else None,
            )
        )
    except Exception:
        logger.exception("memory_remember_failed", run_id=str(state.run_id))


async def _finalize(
    state: RunState,
    events: RunEventRecorder,
    deps: AgentRunDependencies,
    status: RunStatus,
    summary: str,
    limit_hit: AgentLimitHit | None,
) -> None:
    state.is_finishing = True
    await deps.repository.finish_run(
        state.run_id,
        status,
        summary,
        limit_hit.limit.value if limit_hit else None,
        state.operation.id if state.operation else None,
    )
    await events.run_finished(status, summary)
    event_type = FINISHED_EVENT_TYPES.get(status)
    if event_type is not None:
        operation_id = str(state.operation.id) if state.operation else None
        await deps.events.publish(
            _run_event(state, event_type, summary, {"operation_id": operation_id})
        )
    await _finish_calendar_item(state, deps, failed=status is not RunStatus.COMPLETED)


async def _finish_calendar_item(state: RunState, deps: AgentRunDependencies, failed: bool) -> None:
    """Every finished run frees its item, so a bill never stays in `running`.

    A run whose payment executed has paid its item.
    """
    if state.calendar_item_id is None:
        return
    try:
        await deps.calendar.finish_run(state.owner_id, state.calendar_item_id, state.run_id, failed)
        if state.operation is not None and state.operation.status is OperationStatus.EXECUTED:
            await deps.calendar.mark_paid(state.owner_id, state.calendar_item_id)
    except Exception:
        logger.exception("calendar_finish_failed", run_id=str(state.run_id))


async def _finalize_stopped(
    state: RunState, events: RunEventRecorder, deps: AgentRunDependencies, stop: StopRequest
) -> None:
    await events.run_stopped(stop.actor, stop.reason)
    await _finalize(state, events, deps, RunStatus.STOPPED, _stopped_summary(state, stop), None)


def _stopped_summary(state: RunState, stop: StopRequest) -> str:
    summary = f"Detenido por {stop.actor}"
    summary += f": {stop.reason}" if stop.reason else "."
    if state.operation is not None:
        summary += f" Antes de detenerse: {_operation_summary(state)}"
    return summary


def _run_event(
    state: RunState, event_type: DomainEventType, summary: str, extra: dict[str, object]
) -> DomainEvent:
    return DomainEvent(
        type=event_type,
        owner_id=state.owner_id,
        subject_id=state.run_id,
        summary=summary,
        payload={"run_id": str(state.run_id), **extra},
    )


def _failure_summary(state: RunState, limit_hit: AgentLimitHit | None) -> str:
    if limit_hit is not None:
        return limit_explanation(limit_hit)
    if state.operation is not None:
        return _operation_summary(state)
    return FAILED_SUMMARY


def _operation_summary(state: RunState) -> str:
    if state.operation is None:
        return NO_REPLY_SUMMARY
    return state.operation.decisions[-1].explanation
