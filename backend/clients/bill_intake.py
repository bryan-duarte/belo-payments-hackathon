from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from modules.bill_intake.service import BillIntakeService


class BillIntakeClient:
    def __init__(self, service: "BillIntakeService") -> None:
        self._service = service

    async def receive_mail(self, body: bytes, headers: Mapping[str, str]) -> None:
        await self._service.receive_mail(body, headers)

    async def receive_whatsapp(self, body: bytes, headers: Mapping[str, str]) -> None:
        await self._service.receive_whatsapp(body, headers)
