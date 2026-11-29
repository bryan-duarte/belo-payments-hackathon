import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import update

from clients.webhooks import WebhooksClient
from contracts.events import DomainEvent, DomainEventType
from contracts.webhooks import DeliveryStatus, WebhookCreate, WebhookFormat, WebhookUpdate
from core.config import WebhookSettings
from core.db import Pools
from modules.webhooks import (
    InvalidWebhookUrlError,
    WebhookNotFoundError,
    WebhooksRepository,
    WebhooksService,
)
from modules.webhooks.models import WebhookDeliveryRow
from modules.webhooks.signing import sign, verify
from tests.event_recorder import EventRecorder

RECEIVER_URL = "https://alerts.example.com/belo"
SLACK_URL = "https://hooks.slack.com/services/T000/B000/XXXX"


class Receiver:
    """An httpx transport that records requests and answers with scripted status codes."""

    def __init__(self, statuses: list[int] | None = None) -> None:
        self.requests: list[httpx.Request] = []
        self._statuses = list(statuses or [])

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        status = self._statuses.pop(0) if self._statuses else 200
        return httpx.Response(status, text="ok" if status < 400 else "nope")

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self)


def _settings(**overrides: object) -> WebhookSettings:
    return WebhookSettings.model_validate(
        {"max_attempts": 4, "retry_backoff_s": (10, 60, 300), **overrides}
    )


@pytest.fixture(autouse=True)
async def no_leftover_deliveries(pools: Pools) -> None:
    """The dispatcher drains every owner's outbox, so park rows left by earlier tests."""
    async with pools.product.sessionmaker() as session, session.begin():
        await session.execute(
            update(WebhookDeliveryRow)
            .where(WebhookDeliveryRow.status == DeliveryStatus.PENDING.value)
            .values(status=DeliveryStatus.FAILED.value, next_attempt_at=None)
        )


@pytest.fixture
def make_service(pools: Pools) -> Callable[..., WebhooksService]:
    def build(receiver: Receiver, **overrides: object) -> WebhooksService:
        return WebhooksService(
            WebhooksRepository(pools.product.sessionmaker),
            _settings(**overrides),
            transport=receiver.transport,
        )

    return build


def _event(owner_id: UUID, event_type: DomainEventType) -> DomainEvent:
    return DomainEvent(
        type=event_type,
        owner_id=owner_id,
        subject_id=uuid4(),
        summary="Pagaste 40,00 USD a Netflix.",
        payload={"counterparty": "Netflix"},
    )


async def _make_due_now(pools: Pools, delivery_id: UUID) -> None:
    async with pools.product.sessionmaker() as session, session.begin():
        await session.execute(
            update(WebhookDeliveryRow)
            .where(WebhookDeliveryRow.id == delivery_id)
            .values(next_attempt_at=datetime.now(UTC) - timedelta(seconds=1))
        )


def test_signature_round_trip_and_tamper_detection() -> None:
    body = b'{"type":"operation.executed"}'
    header = sign("whsec_test", 1_700_000_000, body)
    assert header.startswith("t=1700000000,v1=")
    assert verify("whsec_test", header, body)
    assert not verify("whsec_test", header, body + b" ")
    assert not verify("whsec_other", header, body)


async def test_bus_event_is_signed_and_delivered_to_subscribed_endpoint(
    make_service: Callable[..., WebhooksService],
) -> None:
    receiver = Receiver()
    service = make_service(receiver)
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(
            url=RECEIVER_URL, event_types=frozenset({DomainEventType.OPERATION_EXECUTED})
        ),
    )
    recorder = EventRecorder()
    recorder.client.subscribe("webhooks", WebhooksClient(service).handle_event)
    await recorder.client.publish(_event(owner_id, DomainEventType.OPERATION_BLOCKED))
    await recorder.client.publish(_event(owner_id, DomainEventType.OPERATION_EXECUTED))

    assert await service.dispatch_due() == 1
    [request] = receiver.requests
    body = json.loads(request.content)
    assert body["type"] == "operation.executed"
    assert body["data"] == {"counterparty": "Netflix"}
    assert request.headers["X-Belo-Event"] == "operation.executed"
    assert verify(created.secret, request.headers["X-Belo-Signature"], request.content)
    [delivery] = await service.deliveries(owner_id, created.id)
    assert delivery.status is DeliveryStatus.SUCCEEDED
    assert delivery.response_status == 200
    assert delivery.attempts == 1


async def test_same_event_is_enqueued_once_per_endpoint(
    make_service: Callable[..., WebhooksService],
) -> None:
    service = make_service(Receiver())
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(url=RECEIVER_URL, event_types=frozenset({DomainEventType.RUN_FAILED})),
    )
    event = _event(owner_id, DomainEventType.RUN_FAILED)
    await service.handle_event(event)
    await service.handle_event(event)
    assert len(await service.deliveries(owner_id, created.id)) == 1


async def test_failed_delivery_retries_with_backoff_then_gives_up(
    pools: Pools, make_service: Callable[..., WebhooksService]
) -> None:
    receiver = Receiver(statuses=[500, 503, 502, 500])
    service = make_service(receiver)
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(url=RECEIVER_URL, event_types=frozenset({DomainEventType.RUN_FAILED})),
    )
    await service.handle_event(_event(owner_id, DomainEventType.RUN_FAILED))

    assert await service.dispatch_due() == 1
    [delivery] = await service.deliveries(owner_id, created.id)
    assert delivery.status is DeliveryStatus.PENDING
    assert delivery.attempts == 1
    assert delivery.response_status == 500
    assert delivery.next_attempt_at is not None
    wait = delivery.next_attempt_at - datetime.now(UTC)
    assert timedelta(seconds=5) < wait <= timedelta(seconds=10)
    assert await service.dispatch_due() == 0

    for _ in range(3):
        await _make_due_now(pools, delivery.id)
        assert await service.dispatch_due() == 1
    [delivery] = await service.deliveries(owner_id, created.id)
    assert delivery.status is DeliveryStatus.FAILED
    assert delivery.attempts == 4
    assert delivery.next_attempt_at is None
    assert len(receiver.requests) == 4


async def test_retry_succeeds_after_transient_error(
    pools: Pools, make_service: Callable[..., WebhooksService]
) -> None:
    receiver = Receiver(statuses=[502, 204])
    service = make_service(receiver)
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(url=RECEIVER_URL, event_types=frozenset({DomainEventType.RUN_FAILED})),
    )
    await service.handle_event(_event(owner_id, DomainEventType.RUN_FAILED))
    await service.dispatch_due()
    [delivery] = await service.deliveries(owner_id, created.id)
    await _make_due_now(pools, delivery.id)
    await service.dispatch_due()
    [delivery] = await service.deliveries(owner_id, created.id)
    assert delivery.status is DeliveryStatus.SUCCEEDED
    assert delivery.attempts == 2
    assert delivery.last_error is None


async def test_slack_url_gets_slack_blocks(make_service: Callable[..., WebhooksService]) -> None:
    receiver = Receiver()
    service = make_service(receiver)
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(
            url=SLACK_URL, event_types=frozenset({DomainEventType.OPERATION_PENDING_APPROVAL})
        ),
    )
    assert created.format is WebhookFormat.SLACK
    await service.handle_event(_event(owner_id, DomainEventType.OPERATION_PENDING_APPROVAL))
    await service.dispatch_due()
    body = json.loads(receiver.requests[0].content)
    assert body["text"] == "Pago esperando tu aprobación: Pagaste 40,00 USD a Netflix."
    assert body["blocks"][0]["text"]["text"] == ":raising_hand: Pago esperando tu aprobación"
    assert body["blocks"][2]["fields"] == [{"type": "mrkdwn", "text": "*Destinatario*\nNetflix"}]
    assert body["blocks"][-1]["elements"][0]["text"].startswith("Kalendium · <!date^")


async def test_send_test_delivers_a_test_event(
    make_service: Callable[..., WebhooksService],
) -> None:
    receiver = Receiver()
    service = make_service(receiver)
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(url=RECEIVER_URL, event_types=frozenset({DomainEventType.RUN_FAILED})),
    )
    queued = await service.send_test(owner_id, created.id)
    assert queued.status is DeliveryStatus.PENDING
    await service.dispatch_due()
    assert json.loads(receiver.requests[0].content)["type"] == "webhook.test"


async def test_paused_endpoint_and_other_owners_get_nothing(
    make_service: Callable[..., WebhooksService],
) -> None:
    receiver = Receiver()
    service = make_service(receiver)
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(url=RECEIVER_URL, event_types=frozenset({DomainEventType.RUN_FAILED})),
    )
    await service.update(owner_id, created.id, WebhookUpdate(active=False))
    await service.handle_event(_event(owner_id, DomainEventType.RUN_FAILED))
    await service.handle_event(_event(uuid4(), DomainEventType.RUN_FAILED))
    await service.dispatch_due()
    assert receiver.requests == []
    with pytest.raises(WebhookNotFoundError):
        await service.deliveries(uuid4(), created.id)


async def test_rotate_secret_changes_signing_key(
    make_service: Callable[..., WebhooksService],
) -> None:
    service = make_service(Receiver())
    owner_id = uuid4()
    created = await service.create(
        owner_id,
        WebhookCreate(url=RECEIVER_URL, event_types=frozenset({DomainEventType.RUN_FAILED})),
    )
    rotated = await service.rotate_secret(owner_id, created.id)
    assert rotated.secret != created.secret
    assert rotated.secret_hint.endswith(rotated.secret[-4:])
    [listed] = await service.list_webhooks(owner_id)
    assert "secret" not in listed.model_dump()


@pytest.mark.parametrize(
    "url",
    [
        "http://alerts.example.com/hook",
        "https://localhost/hook",
        "https://127.0.0.1/hook",
        "https://10.0.0.5/hook",
        "https://169.254.169.254/latest",
        "https://user:pass@alerts.example.com/hook",
        "not a url",
    ],
)
async def test_unsafe_urls_are_rejected(
    url: str, make_service: Callable[..., WebhooksService]
) -> None:
    service = make_service(Receiver())
    with pytest.raises(InvalidWebhookUrlError):
        await service.create(
            uuid4(),
            WebhookCreate(url=url, event_types=frozenset({DomainEventType.RUN_FAILED})),
        )


async def test_insecure_urls_allowed_in_dev_mode(
    make_service: Callable[..., WebhooksService],
) -> None:
    service = make_service(Receiver(), allow_insecure_urls=True)
    created = await service.create(
        uuid4(),
        WebhookCreate(
            url="http://localhost:9000/hook", event_types=frozenset({DomainEventType.RUN_FAILED})
        ),
    )
    assert created.url == "http://localhost:9000/hook"
