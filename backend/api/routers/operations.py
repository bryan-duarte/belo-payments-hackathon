from uuid import UUID

from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.payments import OperationDecisionNote, OperationRecord, OperationStatus

operations_router = APIRouter(prefix="/operations", tags=["operations"])


@operations_router.get("")
async def list_operations(
    user: CurrentUserDep, clients: ClientsDep, status: OperationStatus | None = None
) -> list[OperationRecord]:
    return await clients.payments.list_operations(user.user_id, status)


@operations_router.get("/{operation_id}")
async def get_operation(
    operation_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> OperationRecord:
    return await clients.payments.get_operation(user.user_id, operation_id)


@operations_router.post("/{operation_id}/approve")
async def approve_operation(
    operation_id: UUID, body: OperationDecisionNote, user: CurrentUserDep, clients: ClientsDep
) -> OperationRecord:
    return await clients.payments.approve(user.user_id, operation_id, body.note)


@operations_router.post("/{operation_id}/reject")
async def reject_operation(
    operation_id: UUID, body: OperationDecisionNote, user: CurrentUserDep, clients: ClientsDep
) -> OperationRecord:
    return await clients.payments.reject(user.user_id, operation_id, body.note)
