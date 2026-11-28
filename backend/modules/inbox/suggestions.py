from typing import Protocol
from uuid import UUID

from contracts.inbox import InboxItem


class SuggestionSource(Protocol):
    """Open agent suggestions for the inbox. CER-61 (proactive actions) provides the real one."""

    async def list_open(self, owner_id: UUID) -> list[InboxItem]: ...


class NoSuggestions:
    async def list_open(self, owner_id: UUID) -> list[InboxItem]:
        return []
