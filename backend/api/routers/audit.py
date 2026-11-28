from typing import Annotated

from fastapi import APIRouter, Query

from api.deps import ClientsDep, CurrentUserDep
from contracts.audit import AuditRecord, ChainVerification

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

audit_router = APIRouter(prefix="/audit", tags=["audit"])


@audit_router.get("/records")
async def list_audit_records(
    user: CurrentUserDep,
    clients: ClientsDep,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    before: Annotated[int | None, Query(ge=1)] = None,
) -> list[AuditRecord]:
    return await clients.audit.list_records(user.user_id, limit, before)


@audit_router.get("/verify")
async def verify_audit_chain(clients: ClientsDep) -> ChainVerification:
    return await clients.audit.verify()
