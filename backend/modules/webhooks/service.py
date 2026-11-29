import asyncio
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx

from contracts.events import DomainEvent, DomainEventType
from contracts.webhooks import (
    WEBHOOK_TEST_EVENT_TYPE,
    Webhook,
    WebhookCreate,
    WebhookDelivery,
    WebhookEventTypeInfo,
    WebhookFormat,
    WebhookUpdate,
    WebhookWithSecret,
)
from core.config import WebhookSettings
from core.logging_config import get_logger
from modules.webhooks import formatting, signing
from modules.webhooks.errors import WebhookNotFoundError
from modules.webhooks.models import WebhookRow
from modules.webhooks.repository import ClaimedDelivery, NewDelivery, WebhooksRepository

logger = get_logger(__name__)

DELIVERY_LOG_LIMIT = 50
LEASE_MARGIN_S = 30
SIGNATURE_HEADER = "X-Belo-Signature"
EVENT_TYPE_HEADER = "X-Belo-Event"
EVENT_ID_HEADER = "X-Belo-Event-Id"
DELIVERY_ID_HEADER = "X-Belo-Delivery"
TEST_EVENT_SUMMARY = "Esta es una prueba de Kalendium. Tu webhook está conectado y listo."


class WebhooksService:
    """Outgoing webhooks: endpoint settings, an outbox per event, and a dispatcher.

    `handle_event` is the event bus subscriber. It only writes outbox rows and wakes the
    dispatcher, so the publisher never waits on a customer URL. `run_dispatcher` claims due
    rows, signs and sends them, and schedules retries with backoff.
    """

    def __init__(
        self,
        repository: WebhooksRepository,
        settings: WebhookSettings,
        transport: httpx.AsyncBaseTransport | None = None,
        console_url: str | None = None,
    ) -> None:
        self._repository = repository
        self._settings = settings
        self._console_url = console_url
        self._transport = transport
        self._wake = asyncio.Event()

    def event_types(self) -> list[WebhookEventTypeInfo]:
        return [
            WebhookEventTypeInfo(type=event_type, label=formatting.event_label(event_type))
            for event_type in DomainEventType
        ]

    async def list_webhooks(self, owner_id: UUID) -> list[Webhook]:
        return [_to_webhook(row) for row in await self._repository.list_for_owner(owner_id)]

    async def create(self, owner_id: UUID, create: WebhookCreate) -> WebhookWithSecret:
        url = self._validated(create.url)
        secret = signing.new_secret()
        row = await self._repository.add(
            WebhookRow(
                owner_id=owner_id,
                url=url,
                format=formatting.detect_format(url).value,
                event_types=sorted(create.event_types),
                description=create.description,
                secret=secret,
                active=True,
            )
        )
        logger.info("webhook_created", owner_id=str(owner_id), webhook_id=str(row.id))
        return _with_secret(row)

    async def update(self, owner_id: UUID, webhook_id: UUID, update: WebhookUpdate) -> Webhook:
        changes: dict[str, object] = {}
        if update.url is not None:
            url = self._validated(update.url)
            changes["url"] = url
            changes["format"] = formatting.detect_format(url).value
        if update.event_types is not None:
            changes["event_types"] = sorted(update.event_types)
        if "description" in update.model_fields_set:
            changes["description"] = update.description
        if update.active is not None:
            changes["active"] = update.active
        row = await self._repository.update(owner_id, webhook_id, changes)
        if row is None:
            raise WebhookNotFoundError(str(webhook_id))
        return _to_webhook(row)

    async def rotate_secret(self, owner_id: UUID, webhook_id: UUID) -> WebhookWithSecret:
        row = await self._repository.update(owner_id, webhook_id, {"secret": signing.new_secret()})
        if row is None:
            raise WebhookNotFoundError(str(webhook_id))
        logger.info("webhook_secret_rotated", webhook_id=str(webhook_id))
        return _with_secret(row)

    async def delete(self, owner_id: UUID, webhook_id: UUID) -> None:
        if not await self._repository.delete(owner_id, webhook_id):
            raise WebhookNotFoundError(str(webhook_id))

    async def deliveries(self, owner_id: UUID, webhook_id: UUID) -> list[WebhookDelivery]:
        await self._owned(owner_id, webhook_id)
        return await self._repository.deliveries(owner_id, webhook_id, DELIVERY_LOG_LIMIT)

    async def send_test(self, owner_id: UUID, webhook_id: UUID) -> WebhookDelivery:
        await self._owned(owner_id, webhook_id)
        event_id = uuid4()
        event: dict[str, object] = {
            "event_id": str(event_id),
            "type": WEBHOOK_TEST_EVENT_TYPE,
            "owner_id": str(owner_id),
            "subject_id": None,
            "summary": TEST_EVENT_SUMMARY,
            "payload": {},
            "occurred_at": datetime.now(UTC).isoformat(),
        }
        await self._repository.enqueue(
            [NewDelivery(webhook_id, owner_id, event_id, WEBHOOK_TEST_EVENT_TYPE, event)]
        )
        self._wake.set()
        deliveries = await self._repository.deliveries(owner_id, webhook_id, DELIVERY_LOG_LIMIT)
        return next(delivery for delivery in deliveries if delivery.event_id == event_id)

    async def handle_event(self, event: DomainEvent) -> None:
        webhook_ids = await self._repository.subscribed_webhook_ids(
            event.owner_id, event.type.value
        )
        if not webhook_ids:
            return
        serialized = event.model_dump(mode="json")
        enqueued = await self._repository.enqueue(
            [
                NewDelivery(
                    webhook_id, event.owner_id, event.event_id, event.type.value, serialized
                )
                for webhook_id in webhook_ids
            ]
        )
        logger.info("webhook_deliveries_enqueued", event_type=event.type.value, count=enqueued)
        self._wake.set()

    async def run_dispatcher(self) -> None:
        logger.info("webhook_dispatcher_started")
        async with self._http_client() as client:
            while True:
                try:
                    sent = await self._dispatch_due(client)
                except Exception:
                    logger.exception("webhook_dispatch_pass_failed")
                    sent = 0
                if sent >= self._settings.batch_size:
                    continue
                try:
                    await asyncio.wait_for(self._wake.wait(), self._settings.poll_interval_s)
                except TimeoutError:
                    pass
                self._wake.clear()

    async def dispatch_due(self) -> int:
        """Send every delivery due now, once. The dispatcher loop calls the same pass."""
        async with self._http_client() as client:
            return await self._dispatch_due(client)

    async def _dispatch_due(self, client: httpx.AsyncClient) -> int:
        lease = timedelta(seconds=self._settings.request_timeout_s + LEASE_MARGIN_S)
        claimed = await self._repository.claim_due(self._settings.batch_size, lease)
        await asyncio.gather(*(self._send(client, delivery) for delivery in claimed))
        return len(claimed)

    async def _send(self, client: httpx.AsyncClient, delivery: ClaimedDelivery) -> None:
        body = formatting.render_body(
            delivery.format, delivery.id, delivery.event, self._console_url
        )
        headers = {
            "Content-Type": "application/json",
            "User-Agent": self._settings.user_agent,
            SIGNATURE_HEADER: signing.sign(delivery.secret, int(time.time()), body),
            EVENT_TYPE_HEADER: str(delivery.event["type"]),
            EVENT_ID_HEADER: str(delivery.event["event_id"]),
            DELIVERY_ID_HEADER: str(delivery.id),
        }
        try:
            response = await client.post(delivery.url, content=body, headers=headers)
        except httpx.HTTPError as error:
            await self._record_failure(delivery, None, f"{type(error).__name__}: {error}")
            return
        if response.is_success:
            await self._repository.mark_succeeded(delivery.id, response.status_code)
            logger.info("webhook_delivered", delivery_id=str(delivery.id))
            return
        await self._record_failure(
            delivery, response.status_code, f"HTTP {response.status_code}: {response.text}"
        )

    async def _record_failure(
        self, delivery: ClaimedDelivery, response_status: int | None, error: str
    ) -> None:
        if delivery.attempts >= self._settings.max_attempts:
            await self._repository.mark_failed(delivery.id, response_status, error)
            logger.warning("webhook_delivery_gave_up", delivery_id=str(delivery.id), error=error)
            return
        delay_s = self._settings.retry_backoff_s[delivery.attempts - 1]
        retry_at = datetime.now(UTC) + timedelta(seconds=delay_s)
        await self._repository.mark_retry(delivery.id, response_status, error, retry_at)
        logger.info(
            "webhook_delivery_retry_scheduled",
            delivery_id=str(delivery.id),
            attempt=delivery.attempts,
            retry_in_s=delay_s,
        )

    def _http_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=self._settings.request_timeout_s,
            follow_redirects=False,
            transport=self._transport,
        )

    def _validated(self, url: str) -> str:
        return formatting.validate_url(url, allow_insecure=self._settings.allow_insecure_urls)

    async def _owned(self, owner_id: UUID, webhook_id: UUID) -> WebhookRow:
        row = await self._repository.get(owner_id, webhook_id)
        if row is None:
            raise WebhookNotFoundError(str(webhook_id))
        return row


def _to_webhook(row: WebhookRow) -> Webhook:
    return Webhook.model_validate(_webhook_fields(row))


def _with_secret(row: WebhookRow) -> WebhookWithSecret:
    return WebhookWithSecret.model_validate({**_webhook_fields(row), "secret": row.secret})


def _webhook_fields(row: WebhookRow) -> dict[str, object]:
    return {
        "id": row.id,
        "url": row.url,
        "format": WebhookFormat(row.format),
        "event_types": row.event_types,
        "description": row.description,
        "active": row.active,
        "secret_hint": signing.secret_hint(row.secret),
        "created_at": row.created_at,
    }
