from fastapi import APIRouter, status

from api.deps import ClientsDep, CurrentUserDep
from contracts.gmail import GmailConfirmRequest, GmailConnectionState, GmailConnectStart

gmail_router = APIRouter(prefix="/gmail", tags=["gmail"])


@gmail_router.post("/connect")
async def start_connect(user: CurrentUserDep, clients: ClientsDep) -> GmailConnectStart:
    return await clients.gmail.start_connect(user.user_id)


@gmail_router.post("/confirm")
async def confirm(
    request: GmailConfirmRequest, user: CurrentUserDep, clients: ClientsDep
) -> GmailConnectionState:
    return await clients.gmail.confirm(user.user_id, request.connected_account_id)


@gmail_router.get("/status")
async def get_status(user: CurrentUserDep, clients: ClientsDep) -> GmailConnectionState:
    return await clients.gmail.status(user.user_id)


@gmail_router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect(user: CurrentUserDep, clients: ClientsDep) -> None:
    await clients.gmail.disconnect(user.user_id)
