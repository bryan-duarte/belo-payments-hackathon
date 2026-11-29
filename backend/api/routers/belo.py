from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request, status
from fastapi.responses import RedirectResponse

from api.deps import ClientsDep, CurrentUserDep, SettingsDep
from contracts.belo import BeloConnectionState, BeloConnectStart

CONSOLE_BELO_PATH = "/belo"
CONNECTED_STATUS = "connected"
ERROR_STATUS = "error"
DEMO_CONSENT_PATH = "/demo/belo"

belo_router = APIRouter(prefix="/belo", tags=["belo"])
belo_callback_router = APIRouter(prefix="/belo", tags=["belo"])


@belo_router.get("/connection")
async def get_connection(user: CurrentUserDep, clients: ClientsDep) -> BeloConnectionState:
    return await clients.belo_connection.status(user.user_id)


@belo_router.post("/connect")
async def start_connect(
    user: CurrentUserDep,
    clients: ClientsDep,
    request: Request,
    operate: Annotated[bool, Query()] = False,
) -> BeloConnectStart:
    if user.is_demo:
        console_url = request.app.state.settings.belo.console_url.rstrip("/")
        query = urlencode({"operate": str(operate).lower()})
        return BeloConnectStart(authorize_url=f"{console_url}{DEMO_CONSENT_PATH}?{query}")
    return await clients.belo_connection.start_connect(user.user_id, operate)


@belo_router.delete("/connection", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect(user: CurrentUserDep, clients: ClientsDep) -> None:
    await clients.belo_connection.disconnect(user.user_id)


@belo_callback_router.get("/oauth/callback", include_in_schema=False)
async def oauth_callback(
    clients: ClientsDep,
    settings: SettingsDep,
    state: Annotated[str, Query(max_length=256)] = "",
    code: Annotated[str | None, Query(max_length=4096)] = None,
    error: Annotated[str | None, Query(max_length=256)] = None,
    iss: Annotated[str | None, Query(max_length=2048)] = None,
) -> RedirectResponse:
    result = await clients.belo_connection.finish_connect(state, code, error, iss)
    params = (
        {"status": CONNECTED_STATUS}
        if result.failure is None
        else {"status": ERROR_STATUS, "reason": result.failure.value}
    )
    console_url = settings.belo.console_url.rstrip("/")
    return RedirectResponse(
        f"{console_url}{CONSOLE_BELO_PATH}?{urlencode(params)}", status_code=status.HTTP_302_FOUND
    )
