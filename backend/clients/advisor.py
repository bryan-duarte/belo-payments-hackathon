from typing import TYPE_CHECKING
from uuid import UUID

from contracts.advisor import ScanResult, ScanTrigger, Suggestion, SuggestionStatus
from contracts.inbox import InboxItem

if TYPE_CHECKING:
    from modules.advisor.service import AdvisorService


class AdvisorClient:
    def __init__(self, service: "AdvisorService") -> None:
        self._service = service

    async def scan(self, owner_id: UUID, trigger: ScanTrigger = ScanTrigger.MANUAL) -> ScanResult:
        return await self._service.scan(owner_id, trigger)

    async def scan_everyone(self) -> int:
        return await self._service.scan_everyone()

    async def list_suggestions(
        self, owner_id: UUID, status: SuggestionStatus | None = None
    ) -> list[Suggestion]:
        return await self._service.list_suggestions(owner_id, status)

    async def list_open(self, owner_id: UUID) -> list[InboxItem]:
        """Satisfies the inbox `SuggestionSource` Protocol."""
        return await self._service.list_open_inbox_items(owner_id)

    async def get(self, owner_id: UUID, suggestion_id: UUID) -> Suggestion:
        return await self._service.get(owner_id, suggestion_id)

    async def accept(self, owner_id: UUID, suggestion_id: UUID) -> Suggestion:
        return await self._service.accept(owner_id, suggestion_id)

    async def dismiss(self, owner_id: UUID, suggestion_id: UUID) -> Suggestion:
        return await self._service.dismiss(owner_id, suggestion_id)

    def start_schedule(self) -> None:
        self._service.start_schedule()

    def stop_schedule(self) -> None:
        self._service.stop_schedule()
