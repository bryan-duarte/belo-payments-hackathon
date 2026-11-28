from typing import TYPE_CHECKING
from uuid import UUID

from contracts.memory import (
    DecisionMemoryInput,
    MemoryCreate,
    MemoryKind,
    MemoryRecord,
    MemoryUpdate,
    RunMemoryInput,
)

if TYPE_CHECKING:
    from modules.memory.service import MemoryService


class MemoryClient:
    def __init__(self, service: "MemoryService") -> None:
        self._service = service

    async def recall(
        self, owner_id: UUID, counterparty: str | None, query: str
    ) -> list[MemoryRecord]:
        return await self._service.recall(owner_id, counterparty, query)

    def remember_run_later(self, memory_input: RunMemoryInput) -> None:
        self._service.remember_run_later(memory_input)

    def remember_decision_later(self, memory_input: DecisionMemoryInput) -> None:
        self._service.remember_decision_later(memory_input)

    async def upsert_fact_memory(
        self, owner_id: UUID, source_id: UUID, kind: MemoryKind, text: str, counterparty: str
    ) -> MemoryRecord:
        return await self._service.upsert_fact_memory(owner_id, source_id, kind, text, counterparty)

    async def retire_fact_memory(self, owner_id: UUID, source_id: UUID) -> None:
        await self._service.retire_fact_memory(owner_id, source_id)

    async def list_memories(self, owner_id: UUID) -> list[MemoryRecord]:
        return await self._service.list_memories(owner_id)

    async def create_memory(self, owner_id: UUID, memory: MemoryCreate) -> MemoryRecord:
        return await self._service.create_memory(owner_id, memory)

    async def update_memory(
        self, owner_id: UUID, memory_id: UUID, update: MemoryUpdate
    ) -> MemoryRecord:
        return await self._service.update_memory(owner_id, memory_id, update)

    async def delete_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        await self._service.delete_memory(owner_id, memory_id)
