from collections.abc import Mapping
from typing import TYPE_CHECKING
from uuid import UUID

from contracts.gmail import (
    GmailConnectionState,
    GmailConnectStart,
    MailAttachment,
    MailMessage,
    MailTriggerEvent,
    McpEndpoint,
)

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

    async def search(self, owner_id: UUID, query: str, page_size: int) -> list[MailMessage]:
        """Every matching message, read page by page."""
        return await self._service.search(owner_id, query, page_size)

    async def get_message(self, owner_id: UUID, message_id: str) -> MailMessage:
        return await self._service.get_message(owner_id, message_id)

    async def download_attachment(
        self, owner_id: UUID, message_id: str, attachment: MailAttachment
    ) -> bytes:
        return await self._service.download_attachment(owner_id, message_id, attachment)

    async def parse_webhook(
        self, body: bytes, headers: Mapping[str, str]
    ) -> MailTriggerEvent | None:
        return await self._service.parse_webhook(body, headers)

    async def mcp_session(self, owner_id: UUID) -> McpEndpoint:
        return await self._service.mcp_session(owner_id)
