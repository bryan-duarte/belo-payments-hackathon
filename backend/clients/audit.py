from typing import TYPE_CHECKING
from uuid import UUID

from contracts.audit import AuditRecord, ChainVerification
from contracts.events import DomainEvent

if TYPE_CHECKING:
    from modules.audit.service import AuditService


class AuditClient:
    def __init__(self, service: "AuditService") -> None:
        self._service = service

    async def capture(self, event: DomainEvent) -> None:
        await self._service.capture(event)

    async def relay_once(self) -> int:
        return await self._service.relay_once()

    async def run_relay(self) -> None:
        await self._service.run_relay()

    async def list_records(
        self, owner_id: UUID, limit: int, before_seq: int | None = None
    ) -> list[AuditRecord]:
        return await self._service.list_records(owner_id, limit, before_seq)

    async def verify(self) -> ChainVerification:
        return await self._service.verify()
