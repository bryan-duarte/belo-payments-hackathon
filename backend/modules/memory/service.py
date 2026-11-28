from uuid import UUID

from contracts.memory import DecisionMemoryInput, MemoryPrecedent


class MemoryService:
    async def recall(self, owner_id: UUID, counterparty: str, query: str) -> list[MemoryPrecedent]:
        return []

    def remember_decision_later(self, memory_input: DecisionMemoryInput) -> None:
        return None
