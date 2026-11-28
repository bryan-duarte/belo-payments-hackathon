from collections.abc import AsyncIterator
from typing import TYPE_CHECKING
from uuid import UUID

from contracts.agent import RunDetail, RunEvent, RunView

if TYPE_CHECKING:
    from modules.agent.service import AgentService


class AgentClient:
    def __init__(self, service: "AgentService") -> None:
        self._service = service

    async def start_run(self, owner_id: UUID, instruction: str) -> RunView:
        return await self._service.start_run(owner_id, instruction)

    async def stop_run(
        self, owner_id: UUID, run_id: UUID, actor: str, reason: str | None
    ) -> RunView:
        return await self._service.stop_run(owner_id, run_id, actor, reason)

    async def steer_run(self, owner_id: UUID, run_id: UUID, actor: str, message: str) -> RunView:
        return await self._service.steer_run(owner_id, run_id, actor, message)

    async def get_run(self, owner_id: UUID, run_id: UUID) -> RunDetail:
        return await self._service.get_run(owner_id, run_id)

    async def list_runs(self, owner_id: UUID) -> list[RunView]:
        return await self._service.list_runs(owner_id)

    async def open_event_stream(self, owner_id: UUID, run_id: UUID) -> AsyncIterator[RunEvent]:
        return await self._service.open_event_stream(owner_id, run_id)

    async def sweep_orphans(self) -> int:
        return await self._service.sweep_orphans()
