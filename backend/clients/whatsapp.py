from typing import TYPE_CHECKING
from uuid import UUID

from contracts.whatsapp import WhatsAppState

if TYPE_CHECKING:
    from modules.whatsapp_gateway.service import WhatsAppGatewayService


class WhatsAppClient:
    def __init__(self, service: "WhatsAppGatewayService") -> None:
        self._service = service

    async def register(self, owner_id: UUID, phone: str) -> WhatsAppState:
        return await self._service.register(owner_id, phone)

    async def state(self, owner_id: UUID) -> WhatsAppState:
        return await self._service.state(owner_id)

    async def unregister(self, owner_id: UUID) -> WhatsAppState:
        return await self._service.unregister(owner_id)
