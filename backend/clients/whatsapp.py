from collections.abc import Mapping
from typing import TYPE_CHECKING
from uuid import UUID

from contracts.whatsapp import WhatsAppDocument, WhatsAppSetupStart, WhatsAppState

if TYPE_CHECKING:
    from modules.whatsapp_gateway.service import WhatsAppGatewayService


class WhatsAppClient:
    def __init__(self, service: "WhatsAppGatewayService") -> None:
        self._service = service

    async def register(self, owner_id: UUID, phone: str) -> WhatsAppState:
        return await self._service.register(owner_id, phone)

    async def new_activation(self, owner_id: UUID) -> WhatsAppState:
        return await self._service.new_activation(owner_id)

    async def start_business_connection(self, owner_id: UUID, label: str) -> WhatsAppSetupStart:
        return await self._service.start_business_connection(owner_id, label)

    async def confirm_business_number(
        self, owner_id: UUID, setup_link_id: str, phone_number_id: str
    ) -> WhatsAppState:
        return await self._service.confirm_business_number(owner_id, setup_link_id, phone_number_id)

    async def state(self, owner_id: UUID) -> WhatsAppState:
        return await self._service.state(owner_id)

    async def unregister(self, owner_id: UUID) -> WhatsAppState:
        return await self._service.unregister(owner_id)

    async def parse_webhook(
        self, body: bytes, headers: Mapping[str, str]
    ) -> list[tuple[UUID, WhatsAppDocument]]:
        return await self._service.parse_webhook(body, headers)

    async def download_document(self, document: WhatsAppDocument) -> bytes:
        return await self._service.download_document(document)
