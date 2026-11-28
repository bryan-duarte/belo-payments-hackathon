from typing import TYPE_CHECKING
from uuid import UUID

from contracts.gmail import GmailConnectionState, GmailConnectStart

if TYPE_CHECKING:
    from modules.mail_gateway.service import GmailService


class GmailClient:
    def __init__(self, service: "GmailService") -> None:
        self._service = service

    async def start_connect(self, owner_id: UUID) -> GmailConnectStart:
        return await self._service.start_connect(owner_id)

    async def confirm(self, owner_id: UUID, connected_account_id: str) -> GmailConnectionState:
        return await self._service.confirm(owner_id, connected_account_id)

    async def status(self, owner_id: UUID) -> GmailConnectionState:
        return await self._service.status(owner_id)

    async def disconnect(self, owner_id: UUID) -> None:
        await self._service.disconnect(owner_id)
