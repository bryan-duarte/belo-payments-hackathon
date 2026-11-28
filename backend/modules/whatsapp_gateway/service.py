from uuid import UUID

from contracts.whatsapp import WhatsAppState
from core.config import KapsoSettings
from core.logging_config import get_logger
from modules.whatsapp_gateway import kapso
from modules.whatsapp_gateway.repository import WhatsAppPhonesRepository

logger = get_logger(__name__)


class WhatsAppGatewayService:
    def __init__(self, repository: WhatsAppPhonesRepository, settings: KapsoSettings) -> None:
        self._repository = repository
        self._settings = settings

    async def register(self, owner_id: UUID, raw_phone: str) -> WhatsAppState:
        phone_e164 = kapso.normalize_user_phone(raw_phone)
        await self._repository.register(owner_id, phone_e164)
        logger.info("whatsapp_phone_registered", owner_id=str(owner_id))
        return self._state(phone_e164)

    async def state(self, owner_id: UUID) -> WhatsAppState:
        return self._state(await self._repository.phone_of(owner_id))

    async def unregister(self, owner_id: UUID) -> WhatsAppState:
        await self._repository.delete(owner_id)
        logger.info("whatsapp_phone_unregistered", owner_id=str(owner_id))
        return self._state(None)

    def _state(self, phone_e164: str | None) -> WhatsAppState:
        return WhatsAppState(
            phone=phone_e164, sandbox_display_number=self._settings.sandbox_display_number
        )
