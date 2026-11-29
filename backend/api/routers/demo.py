from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.belo import BeloConnectionState
from contracts.whatsapp import WhatsAppState
from contracts.demo import DemoBeloAuthorize, DemoInfo, DemoScenarioRequest, DemoScenarioResult

demo_router = APIRouter(prefix="/demo", tags=["demo"])


@demo_router.get("/info")
async def demo_info(clients: ClientsDep) -> DemoInfo:
    return clients.demo_mode.info()


@demo_router.post("/scenarios")
async def run_scenario(
    request: DemoScenarioRequest, user: CurrentUserDep, clients: ClientsDep
) -> DemoScenarioResult:
    return await clients.demo_mode.run(user.user_id, request)


@demo_router.post("/belo/authorize")
async def authorize_belo(
    request: DemoBeloAuthorize, user: CurrentUserDep, clients: ClientsDep
) -> BeloConnectionState:
    return await clients.demo_mode.connect_belo(user.user_id, request.operate)


@demo_router.post("/whatsapp/connect")
async def connect_whatsapp(user: CurrentUserDep, clients: ClientsDep) -> WhatsAppState:
    return await clients.demo_mode.connect_whatsapp(user.user_id)
