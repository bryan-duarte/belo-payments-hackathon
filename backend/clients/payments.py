from typing import TYPE_CHECKING
from uuid import UUID

from contracts.payments import OperationRecord, OperationStatus, PaymentRequest

if TYPE_CHECKING:
    from modules.payments.service import PaymentsService


class PaymentsClient:
    def __init__(self, service: "PaymentsService") -> None:
        self._service = service

    async def request_payment(self, request: PaymentRequest) -> OperationRecord:
        return await self._service.request_payment(request)

    async def approve(
        self, owner_id: UUID, operation_id: UUID, note: str | None
    ) -> OperationRecord:
        return await self._service.approve(owner_id, operation_id, note)

    async def reject(self, owner_id: UUID, operation_id: UUID, note: str | None) -> OperationRecord:
        return await self._service.reject(owner_id, operation_id, note)

    async def list_operations(
        self, owner_id: UUID, status: OperationStatus | None
    ) -> list[OperationRecord]:
        return await self._service.list_operations(owner_id, status)

    async def reconcile_unfinished(self) -> int:
        return await self._service.reconcile_unfinished()

    async def get_operation(self, owner_id: UUID, operation_id: UUID) -> OperationRecord:
        return await self._service.get_operation(owner_id, operation_id)
