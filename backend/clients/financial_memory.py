from typing import TYPE_CHECKING
from uuid import UUID

from contracts.events import DomainEvent
from contracts.financial_memory import (
    FinancialEvent,
    FinancialFact,
    FinancialProfile,
    GenerationMode,
    GenerationReport,
)

if TYPE_CHECKING:
    from modules.financial_memory.service import FinancialMemoryService


class FinancialMemoryClient:
    def __init__(self, service: "FinancialMemoryService") -> None:
        self._service = service

    async def generate(self, owner_id: UUID, mode: GenerationMode) -> GenerationReport:
        return await self._service.generate(owner_id, mode)

    async def refresh_after_ingest(self, event: DomainEvent) -> None:
        await self._service.refresh_after_ingest(event)

    async def profile(self, owner_id: UUID) -> FinancialProfile:
        return await self._service.profile(owner_id)

    async def facts(self, owner_id: UUID) -> list[FinancialFact]:
        return await self._service.facts(owner_id)

    async def events(self, owner_id: UUID) -> list[FinancialEvent]:
        return await self._service.events(owner_id)
