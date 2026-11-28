from typing import TYPE_CHECKING
from uuid import UUID

from contracts.events import DomainEvent
from contracts.webhooks import (
    Webhook,
    WebhookCreate,
    WebhookDelivery,
    WebhookEventTypeInfo,
    WebhookUpdate,
    WebhookWithSecret,
)

if TYPE_CHECKING:
    from modules.webhooks.service import WebhooksService


class WebhooksClient:
    def __init__(self, service: "WebhooksService") -> None:
        self._service = service

    def event_types(self) -> list[WebhookEventTypeInfo]:
        return self._service.event_types()

    async def list_webhooks(self, owner_id: UUID) -> list[Webhook]:
        return await self._service.list_webhooks(owner_id)

    async def create(self, owner_id: UUID, create: WebhookCreate) -> WebhookWithSecret:
        return await self._service.create(owner_id, create)

    async def update(self, owner_id: UUID, webhook_id: UUID, update: WebhookUpdate) -> Webhook:
        return await self._service.update(owner_id, webhook_id, update)

    async def rotate_secret(self, owner_id: UUID, webhook_id: UUID) -> WebhookWithSecret:
        return await self._service.rotate_secret(owner_id, webhook_id)

    async def delete(self, owner_id: UUID, webhook_id: UUID) -> None:
        await self._service.delete(owner_id, webhook_id)

    async def deliveries(self, owner_id: UUID, webhook_id: UUID) -> list[WebhookDelivery]:
        return await self._service.deliveries(owner_id, webhook_id)

    async def send_test(self, owner_id: UUID, webhook_id: UUID) -> WebhookDelivery:
        return await self._service.send_test(owner_id, webhook_id)

    async def handle_event(self, event: DomainEvent) -> None:
        await self._service.handle_event(event)

    async def run_dispatcher(self) -> None:
        await self._service.run_dispatcher()
