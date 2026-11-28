from uuid import UUID

from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.advisor import ScanResult, ScanTrigger, Suggestion, SuggestionStatus

advisor_router = APIRouter(prefix="/advisor", tags=["advisor"])


@advisor_router.post("/scan")
async def scan_now(user: CurrentUserDep, clients: ClientsDep) -> ScanResult:
    return await clients.advisor.scan(user.user_id, ScanTrigger.MANUAL)


@advisor_router.get("/suggestions")
async def list_suggestions(
    user: CurrentUserDep, clients: ClientsDep, status: SuggestionStatus | None = None
) -> list[Suggestion]:
    return await clients.advisor.list_suggestions(user.user_id, status)


@advisor_router.get("/suggestions/{suggestion_id}")
async def get_suggestion(
    suggestion_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> Suggestion:
    return await clients.advisor.get(user.user_id, suggestion_id)


@advisor_router.post("/suggestions/{suggestion_id}/accept")
async def accept_suggestion(
    suggestion_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> Suggestion:
    return await clients.advisor.accept(user.user_id, suggestion_id)


@advisor_router.post("/suggestions/{suggestion_id}/dismiss")
async def dismiss_suggestion(
    suggestion_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> Suggestion:
    return await clients.advisor.dismiss(user.user_id, suggestion_id)
