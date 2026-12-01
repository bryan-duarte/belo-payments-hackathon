import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID

from clients.guardrails import GuardrailsClient
from clients.realtime import RealtimeSubscription
from contracts.agent import (
    LIVE_RUN_STATUSES,
    RunControlAction,
    RunControlCommand,
    RunDetail,
    RunEvent,
    RunEventType,
    RunPurpose,
    RunView,
)
from contracts.calendar import PAYABLE_KINDS, CalendarItem, CalendarItemKind, CalendarItemStatus
from contracts.events import DomainEvent, DomainEventType
from contracts.guardrails import GuardrailCheckRequest
from contracts.realtime import RealtimeEvent
from core.background import ExecutionRegistry
from core.logging_config import get_logger
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.errors import RunNotLiveError
from modules.agent.events import RunEventRecorder, control_channel, run_channel
from modules.agent.runner import run_execution

logger = get_logger(__name__)

RESTART_SUMMARY = "El servidor se reinició durante esta tarea."
RUN_LIST_LIMIT = 50


REQUEST_ITEM_STATUSES = {
    DomainEventType.OPERATION_PENDING_APPROVAL: CalendarItemStatus.AWAITING_PAYMENT,
    DomainEventType.OPERATION_BLOCKED: CalendarItemStatus.BLOCKED,
    DomainEventType.OPERATION_REJECTED: CalendarItemStatus.BLOCKED,
    DomainEventType.OPERATION_EXECUTED: CalendarItemStatus.PAID,
}
"""The calendar status of a bill for each state of its transfer request."""


class AgentService:
    def __init__(
        self,
        deps: AgentRunDependencies,
        guardrails: GuardrailsClient,
        registry: ExecutionRegistry,
    ) -> None:
        self._deps = deps
        self._repository = deps.repository
        self._payments = deps.payments
        self._guardrails = guardrails
        self._registry = registry

    async def start_run(self, owner_id: UUID, instruction: str) -> RunView:
        await self._guardrails.require_allowed(GuardrailCheckRequest(context=instruction))
        run = await self._repository.create_run(owner_id, instruction)
        self._registry.spawn(
            run.id, run_execution(run.id, owner_id, instruction, self._deps), owner_id=owner_id
        )
        logger.info("agent_run_started", run_id=str(run.id), owner_id=str(owner_id))
        return run

    async def start_task_run(
        self,
        owner_id: UUID,
        purpose: RunPurpose,
        instruction: str,
        calendar_item_id: UUID | None,
        title: str | None = None,
    ) -> RunView:
        """Code builds the instruction, so it skips the instruction guardrail."""
        run = await self._repository.create_run(
            owner_id, instruction, purpose, calendar_item_id, title
        )
        self._registry.spawn(
            run.id,
            run_execution(run.id, owner_id, instruction, self._deps, purpose, calendar_item_id),
            owner_id=owner_id,
        )
        logger.info(
            "agent_task_run_started",
            run_id=str(run.id),
            owner_id=str(owner_id),
            purpose=purpose.value,
        )
        return run

    async def launch_calendar_run(self, item: CalendarItem) -> UUID:
        purpose = calendar_run_purpose(item)
        run = await self.start_task_run(
            item.owner_id, purpose, calendar_instruction(item), item.id, item.title
        )
        return run.id

    async def runs_for_items(self, owner_id: UUID, item_ids: list[UUID]) -> list[RunView]:
        return await self._repository.list_runs_for_items(owner_id, item_ids)

    async def stop_run(
        self, owner_id: UUID, run_id: UUID, actor: str, reason: str | None
    ) -> RunView:
        run = await self._live_run(owner_id, run_id)
        await self._send_control(run_id, RunControlAction.STOP, actor, reason)
        logger.info("agent_run_stop_requested", run_id=str(run_id), actor=actor)
        return run

    async def steer_run(self, owner_id: UUID, run_id: UUID, actor: str, message: str) -> RunView:
        run = await self._live_run(owner_id, run_id)
        await self._guardrails.require_allowed(GuardrailCheckRequest(context=message))
        recorder = RunEventRecorder(run_id, self._repository, self._deps.realtime)
        await recorder.steer_requested(message, actor)
        await self._send_control(run_id, RunControlAction.STEER, actor, message)
        logger.info("agent_run_steered", run_id=str(run_id), actor=actor)
        return run

    async def _live_run(self, owner_id: UUID, run_id: UUID) -> RunView:
        run = await self._repository.get_run(owner_id, run_id)
        if run.status not in LIVE_RUN_STATUSES:
            raise RunNotLiveError(str(run_id))
        return run

    async def _send_control(
        self, run_id: UUID, action: RunControlAction, actor: str, message: str | None
    ) -> None:
        command = RunControlCommand(action=action, actor=actor, message=message)
        await self._deps.realtime.publish(
            RealtimeEvent(
                channel=control_channel(run_id),
                type=action.value,
                payload=command.model_dump(mode="json"),
                at=datetime.now(UTC),
            )
        )

    async def get_run(self, owner_id: UUID, run_id: UUID) -> RunDetail:
        run = await self._repository.get_run(owner_id, run_id)
        operation = (
            await self._payments.get_operation(owner_id, run.operation_id)
            if run.operation_id is not None
            else None
        )
        return RunDetail(
            **run.model_dump(),
            events=await self._repository.list_events(run_id),
            operation=operation,
        )

    async def settle_item_after_transfer(self, event: DomainEvent) -> None:
        """The bill of a run follows its transfer request: waiting, blocked, or paid."""
        run_id = event.payload.get("run_id")
        status = REQUEST_ITEM_STATUSES.get(event.type)
        if status is None or not isinstance(run_id, str):
            return
        run = await self._repository.get_run(event.owner_id, UUID(run_id))
        if run.calendar_item_id is None:
            return
        await self._deps.calendar.record_request(event.owner_id, run.calendar_item_id, status)

    async def list_runs(self, owner_id: UUID) -> list[RunView]:
        return await self._repository.list_runs(owner_id, RUN_LIST_LIMIT)

    async def open_event_stream(self, owner_id: UUID, run_id: UUID) -> AsyncIterator[RunEvent]:
        await self._repository.get_run(owner_id, run_id)
        subscription = self._deps.realtime.subscribe(run_channel(run_id))
        try:
            stored_events = await self._repository.list_events(run_id)
        except Exception:
            await subscription.aclose()
            raise
        return _replay_then_follow(stored_events, subscription)

    async def sweep_orphans(self) -> int:
        swept_runs = await self._repository.fail_unfinished_runs(RESTART_SUMMARY)
        if swept_runs:
            logger.warning("agent_runs_swept", count=len(swept_runs))
        for run in swept_runs:
            if run.calendar_item_id is not None:
                await self._deps.calendar.finish_run(
                    run.owner_id, run.calendar_item_id, run.id, failed=True
                )
        return len(swept_runs)


def calendar_run_purpose(item: CalendarItem) -> RunPurpose:
    if item.kind is CalendarItemKind.RESEARCH:
        return RunPurpose.RESEARCH
    if item.kind in PAYABLE_KINDS:
        return RunPurpose.BILL_ORDER
    raise ValueError(f"a {item.kind.value} item does not run an agent")


def calendar_instruction(item: CalendarItem) -> str:
    if item.kind is CalendarItemKind.RESEARCH:
        query = item.details.get("query")
        if not query:
            raise ValueError("a research item has no query")
        return f"{item.title}.\nConsulta de investigación: {json.dumps(query, ensure_ascii=False)}"
    return f"{item.title}: revisa la cuenta y prepara la orden de pago Belo."


async def _replay_then_follow(
    stored_events: list[RunEvent],
    subscription: RealtimeSubscription,
) -> AsyncIterator[RunEvent]:
    last_seq = 0
    try:
        for stored_event in stored_events:
            yield stored_event
            last_seq = stored_event.seq
            if stored_event.type is RunEventType.RUN_FINISHED:
                return
        async for realtime_event in subscription:
            live_event = RunEvent.model_validate(realtime_event.payload)
            if live_event.seq <= last_seq:
                continue
            yield live_event
            last_seq = live_event.seq
            if live_event.type is RunEventType.RUN_FINISHED:
                return
    finally:
        await subscription.aclose()
