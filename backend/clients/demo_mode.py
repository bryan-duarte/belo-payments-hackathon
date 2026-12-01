from typing import TYPE_CHECKING
from uuid import UUID

from clients.events import EventsClient
from contracts.belo import BeloConnectionState
from contracts.demo import DemoInfo, DemoScenarioRequest, DemoScenarioResult
from contracts.whatsapp import WhatsAppState

if TYPE_CHECKING:
    from modules.demo_mode.service import DemoModeService


class DemoModeClient:
    def __init__(self, service: "DemoModeService") -> None:
        self._service = service

    def info(self) -> DemoInfo:
        return self._service.info()

    async def run(self, owner_id: UUID, request: DemoScenarioRequest) -> DemoScenarioResult:
        return await self._service.run(owner_id, request)

    async def connect_belo(self, owner_id: UUID, operate: bool) -> BeloConnectionState:
        return await self._service.connect_belo(owner_id, operate)

    async def connect_whatsapp(self, owner_id: UUID) -> WhatsAppState:
        return await self._service.connect_whatsapp(owner_id)

    def subscribe(self, events: EventsClient) -> None:
        self._service.subscribe(events)
