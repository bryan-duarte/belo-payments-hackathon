from collections.abc import Iterable

from contracts.memory import MemoryRecord

MENTIONED_COUNTERPARTY = 0
GENERAL_MEMORY = 1
OTHER_COUNTERPARTY = 2


def rank_for_request(
    memories: Iterable[MemoryRecord], request_text: str, limit: int
) -> list[MemoryRecord]:
    lowered_request = request_text.casefold()
    newest_first = sorted(memories, key=lambda memory: memory.updated_at, reverse=True)
    return sorted(newest_first, key=lambda memory: _group(memory, lowered_request))[:limit]


def _group(memory: MemoryRecord, lowered_request: str) -> int:
    if memory.counterparty is None:
        return GENERAL_MEMORY
    if memory.counterparty.casefold() in lowered_request:
        return MENTIONED_COUNTERPARTY
    return OTHER_COUNTERPARTY
