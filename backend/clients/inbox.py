from typing import TYPE_CHECKING
from uuid import UUID

from clients.realtime import RealtimeSubscription
from contracts.inbox import InboxView

if TYPE_CHECKING:
    from modules.inbox.service import InboxService


class InboxClient:
    def __init__(self, service: "InboxService") -> None:
        self._service = service

    async def view(self, owner_id: UUID) -> InboxView:
        return await self._service.view(owner_id)

    def follow(self, owner_id: UUID) -> RealtimeSubscription:
        return self._service.follow(owner_id)
