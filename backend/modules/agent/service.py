from collections.abc import AsyncIterator
from uuid import UUID

from clients.guardrails import GuardrailsClient
from clients.realtime import RealtimeSubscription
from contracts.agent import RunDetail, RunEvent, RunEventType, RunStatus, RunView
from contracts.guardrails import GuardrailCheckRequest
from core.background import ExecutionRegistry
from core.logging_config import get_logger
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import run_channel
from modules.agent.runner import run_execution

logger = get_logger(__name__)

RESTART_SUMMARY = "The server restarted during this run."
RUN_LIST_LIMIT = 50
FINISHED_RUN_STATUSES = frozenset({RunStatus.COMPLETED, RunStatus.FAILED})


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

    async def list_runs(self, owner_id: UUID) -> list[RunView]:
        return await self._repository.list_runs(owner_id, RUN_LIST_LIMIT)

    async def open_event_stream(self, owner_id: UUID, run_id: UUID) -> AsyncIterator[RunEvent]:
        await self._repository.get_run(owner_id, run_id)
        subscription = self._deps.realtime.subscribe(run_channel(run_id))
        stored_events = await self._repository.list_events(run_id)
        run = await self._repository.get_run(owner_id, run_id)
        return _replay_then_follow(stored_events, subscription, run.status in FINISHED_RUN_STATUSES)

    async def sweep_orphans(self) -> int:
        swept_count = await self._repository.fail_unfinished_runs(RESTART_SUMMARY)
        if swept_count:
            logger.warning("agent_runs_swept", count=swept_count)
        return swept_count


async def _replay_then_follow(
    stored_events: list[RunEvent],
    subscription: RealtimeSubscription,
    run_already_finished: bool,
) -> AsyncIterator[RunEvent]:
    last_seq = 0
    try:
        for stored_event in stored_events:
            yield stored_event
            last_seq = stored_event.seq
        if run_already_finished:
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
