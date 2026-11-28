from typing import TYPE_CHECKING
from uuid import UUID

from contracts.memory import DecisionMemoryInput, MemoryPrecedent

if TYPE_CHECKING:
    from modules.memory.service import MemoryService


class MemoryClient:
    def __init__(self, service: "MemoryService") -> None:
        self._service = service

    async def recall(self, owner_id: UUID, counterparty: str, query: str) -> list[MemoryPrecedent]:
        return await self._service.recall(owner_id, counterparty, query)

    def remember_decision_later(self, memory_input: DecisionMemoryInput) -> None:
        self._service.remember_decision_later(memory_input)
