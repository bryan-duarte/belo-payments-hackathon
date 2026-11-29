from fastapi import APIRouter, status

from api.deps import ClientsDep, CurrentUserDep
from contracts.whatsapp import (
    ConfirmWhatsAppNumberRequest,
    WhatsAppRegistration,
    WhatsAppSetupStart,
    WhatsAppState,
)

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


@whatsapp_router.post("/activation")
async def new_activation(user: CurrentUserDep, clients: ClientsDep) -> WhatsAppState:
    return await clients.whatsapp.new_activation(user.user_id)


@whatsapp_router.post("/own-number", status_code=status.HTTP_201_CREATED)
async def start_own_number(user: CurrentUserDep, clients: ClientsDep) -> WhatsAppSetupStart:
    return await clients.whatsapp.start_business_connection(user.user_id, user.email)


@whatsapp_router.post("/own-number/confirm")
async def confirm_own_number(
    body: ConfirmWhatsAppNumberRequest, user: CurrentUserDep, clients: ClientsDep
) -> WhatsAppState:
    return await clients.whatsapp.confirm_business_number(
        user.user_id, body.setup_link_id, body.phone_number_id
    )
