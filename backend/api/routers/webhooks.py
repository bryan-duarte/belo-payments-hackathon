from uuid import UUID

from fastapi import APIRouter, status

from api.deps import ClientsDep, CurrentUserDep
from contracts.webhooks import (
    Webhook,
    WebhookCreate,
    WebhookDelivery,
    WebhookEventTypeInfo,
    WebhookUpdate,
    WebhookWithSecret,
)

webhooks_router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@webhooks_router.get("/event-types")
async def list_event_types(clients: ClientsDep) -> list[WebhookEventTypeInfo]:
    return clients.webhooks.event_types()


@webhooks_router.get("")
async def list_webhooks(user: CurrentUserDep, clients: ClientsDep) -> list[Webhook]:
    return await clients.webhooks.list_webhooks(user.user_id)


@webhooks_router.post("", status_code=status.HTTP_201_CREATED)
async def create_webhook(
    body: WebhookCreate, user: CurrentUserDep, clients: ClientsDep
) -> WebhookWithSecret:
    return await clients.webhooks.create(user.user_id, body)


@webhooks_router.patch("/{webhook_id}")
async def update_webhook(
    webhook_id: UUID, body: WebhookUpdate, user: CurrentUserDep, clients: ClientsDep
) -> Webhook:
    return await clients.webhooks.update(user.user_id, webhook_id, body)


@webhooks_router.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(webhook_id: UUID, user: CurrentUserDep, clients: ClientsDep) -> None:
    await clients.webhooks.delete(user.user_id, webhook_id)


@webhooks_router.post("/{webhook_id}/rotate-secret")
async def rotate_webhook_secret(
    webhook_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> WebhookWithSecret:
    return await clients.webhooks.rotate_secret(user.user_id, webhook_id)


@webhooks_router.post("/{webhook_id}/test", status_code=status.HTTP_202_ACCEPTED)
async def send_test_webhook(
    webhook_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> WebhookDelivery:
    return await clients.webhooks.send_test(user.user_id, webhook_id)


@webhooks_router.get("/{webhook_id}/deliveries")
async def list_webhook_deliveries(
    webhook_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> list[WebhookDelivery]:
    return await clients.webhooks.deliveries(user.user_id, webhook_id)
