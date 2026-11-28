from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.whatsapp import WhatsAppRegistration, WhatsAppState

whatsapp_router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])


@whatsapp_router.get("")
async def get_whatsapp(user: CurrentUserDep, clients: ClientsDep) -> WhatsAppState:
    return await clients.whatsapp.state(user.user_id)


@whatsapp_router.put("/phone")
async def register_phone(
    body: WhatsAppRegistration, user: CurrentUserDep, clients: ClientsDep
) -> WhatsAppState:
    return await clients.whatsapp.register(user.user_id, body.phone)


@whatsapp_router.delete("/phone")
async def unregister_phone(user: CurrentUserDep, clients: ClientsDep) -> WhatsAppState:
    return await clients.whatsapp.unregister(user.user_id)
