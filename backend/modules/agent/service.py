from uuid import UUID

from clients.payments import PaymentsClient
from contracts.agent import RunDetail, RunView
from core.logging_config import get_logger
from modules.agent.repository import AgentRepository

logger = get_logger(__name__)

RESTART_SUMMARY = "The server restarted during this run."
RUN_LIST_LIMIT = 50


class AgentService:
    def __init__(self, repository: AgentRepository, payments: PaymentsClient) -> None:
        self._repository = repository
        self._payments = payments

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

    async def sweep_orphans(self) -> int:
        swept_count = await self._repository.fail_unfinished_runs(RESTART_SUMMARY)
        if swept_count:
            logger.warning("agent_runs_swept", count=swept_count)
        return swept_count
