from uuid import UUID

from fastapi import APIRouter, status

from api.deps import ClientsDep, CurrentUserDep
from contracts.memory import MemoryCreate, MemoryRecord, MemoryUpdate

memories_router = APIRouter(prefix="/memories", tags=["memories"])


@memories_router.get("")
async def list_memories(user: CurrentUserDep, clients: ClientsDep) -> list[MemoryRecord]:
    return await clients.memory.list_memories(user.user_id)


@memories_router.post("", status_code=status.HTTP_201_CREATED)
async def create_memory(
    body: MemoryCreate, user: CurrentUserDep, clients: ClientsDep
) -> MemoryRecord:
    return await clients.memory.create_memory(user.user_id, body)


@memories_router.patch("/{memory_id}")
async def update_memory(
    memory_id: UUID, body: MemoryUpdate, user: CurrentUserDep, clients: ClientsDep
) -> MemoryRecord:
    return await clients.memory.update_memory(user.user_id, memory_id, body)


@memories_router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(memory_id: UUID, user: CurrentUserDep, clients: ClientsDep) -> None:
    await clients.memory.delete_memory(user.user_id, memory_id)
