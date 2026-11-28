from fastapi import APIRouter, Request, status

from api.deps import ClientsDep

intake_webhooks_router = APIRouter(prefix="/webhooks", tags=["intake"])


@intake_webhooks_router.post("/mail", status_code=status.HTTP_202_ACCEPTED)
async def mail_webhook(request: Request, clients: ClientsDep) -> None:
    await clients.bill_intake.receive_mail(await request.body(), request.headers)


@intake_webhooks_router.post("/whatsapp", status_code=status.HTTP_202_ACCEPTED)
async def whatsapp_webhook(request: Request, clients: ClientsDep) -> None:
    await clients.bill_intake.receive_whatsapp(await request.body(), request.headers)
