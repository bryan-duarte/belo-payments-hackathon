from collections.abc import Mapping
from dataclasses import dataclass
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from api.app import create_app
from clients.bill_intake import BillIntakeClient
from clients.whatsapp import WhatsAppClient
from contracts.bill_intake import MessageSource, MessageStatus
from contracts.gmail import MailTriggerEvent
from core.background import ExecutionRegistry
from core.db import Pools
from modules.bill_intake import BillIntakeDependencies, BillIntakeService, InboundMessagesRepository
from modules.mail_gateway import WebhookSignatureError
from tests.fake_statement_pipeline import statement_message
from tests.test_whatsapp_webhooks import (
    _document_payload,
    _registered_owner,
    _signed,
)
from tests.test_whatsapp_webhooks import (
    _service as whatsapp_service,
)

GOOD_SIGNATURE = "good"


@dataclass
class FakeGmailWebhooks:
    """Gmail.parse_webhook: a known account gives the event, an unknown one gives None."""

    event: MailTriggerEvent | None

    async def parse_webhook(
        self, body: bytes, headers: Mapping[str, str]
    ) -> MailTriggerEvent | None:
        if headers.get("webhook-signature") != GOOD_SIGNATURE:
            raise WebhookSignatureError
        return self.event


@dataclass
class Intake:
    app: FastAPI
    repository: InboundMessagesRepository
    registry: ExecutionRegistry


def _intake(pools: Pools, event: MailTriggerEvent | None) -> Intake:
    repository = InboundMessagesRepository(pools.product.sessionmaker)
    registry = ExecutionRegistry()
    service = BillIntakeService(
        BillIntakeDependencies(
            repository=repository,
            gmail=FakeGmailWebhooks(event),  # type: ignore[arg-type]
            whatsapp=WhatsAppClient(whatsapp_service(pools)),
            registry=registry,
        )
    )
    app = create_app()
    app.state.clients = SimpleNamespace(bill_intake=BillIntakeClient(service))
    return Intake(app, repository, registry)


def _mail_event(owner_id: UUID) -> MailTriggerEvent:
    message = statement_message(10, "oct.pdf").model_copy(update={"message_id": uuid4().hex})
    return MailTriggerEvent(owner_id=owner_id, connected_account_id="ca_1", message=message)


async def _post(app: FastAPI, path: str, body: bytes, headers: dict[str, str]) -> int:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        response = await http.post(path, content=body, headers=headers)
    return response.status_code


async def test_a_replayed_mail_delivery_stores_one_row(pools: Pools) -> None:
    owner_id = uuid4()
    intake = _intake(pools, _mail_event(owner_id))
    headers = {"webhook-signature": GOOD_SIGNATURE}

    first = await _post(intake.app, "/webhooks/mail", b"{}", headers)
    replay = await _post(intake.app, "/webhooks/mail", b"{}", headers)
    await intake.registry.shutdown()

    assert (first, replay) == (202, 202)
    [stored] = await intake.repository.list_for(owner_id)
    assert stored.source == MessageSource.GMAIL
    assert stored.sender == "BCI <estados@bci.cl>"


@pytest.mark.parametrize("path", ["/webhooks/mail", "/webhooks/whatsapp"])
async def test_a_bad_signature_returns_401(pools: Pools, path: str) -> None:
    owner_id = uuid4()
    intake = _intake(pools, _mail_event(owner_id))

    status_code = await _post(intake.app, path, b"{}", {"webhook-signature": "forged"})

    assert status_code == 401
    assert await intake.repository.list_for(owner_id) == []


async def test_an_unknown_mail_account_returns_202_and_stores_nothing(pools: Pools) -> None:
    intake = _intake(pools, None)

    status_code = await _post(
        intake.app, "/webhooks/mail", b"{}", {"webhook-signature": GOOD_SIGNATURE}
    )

    assert status_code == 202


async def test_a_whatsapp_document_is_stored_once(pools: Pools) -> None:
    intake = _intake(pools, None)
    owner_id, phone = await _registered_owner(whatsapp_service(pools))
    body, headers = _signed(_document_payload(phone))

    first = await _post(intake.app, "/webhooks/whatsapp", body, headers)
    replay = await _post(intake.app, "/webhooks/whatsapp", body, headers)
    await intake.registry.shutdown()

    assert (first, replay) == (202, 202)
    [stored] = await intake.repository.list_for(owner_id)
    assert stored.source == MessageSource.WHATSAPP
    assert stored.subject == "Cuenta luz.pdf"
    assert stored.status == MessageStatus.RECEIVED
