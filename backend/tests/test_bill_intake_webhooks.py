from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from api.app import create_app
from clients.bill_intake import BillIntakeClient
from clients.whatsapp import WhatsAppClient
from contracts.bill_intake import MessageSource
from contracts.gmail import MailTriggerEvent
from core.db import Pools
from tests.fake_bill_intake import GOOD_SIGNATURE, IntakeHarness, build_intake
from tests.fake_statement_pipeline import statement_message
from tests.test_whatsapp_webhooks import _document_payload, _registered_owner, _signed
from tests.test_whatsapp_webhooks import _service as whatsapp_service


def _app(harness: IntakeHarness) -> FastAPI:
    app = create_app()
    app.state.clients = SimpleNamespace(bill_intake=BillIntakeClient(harness.service))
    return app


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
    harness = build_intake(pools)
    harness.gmail.event = _mail_event(owner_id)
    headers = {"webhook-signature": GOOD_SIGNATURE}

    first = await _post(_app(harness), "/webhooks/mail", b"{}", headers)
    replay = await _post(_app(harness), "/webhooks/mail", b"{}", headers)
    await harness.registry.shutdown()

    assert (first, replay) == (202, 202)
    [stored] = await harness.repository.list_for(owner_id)
    assert stored.source == MessageSource.GMAIL
    assert stored.sender == "BCI <estados@bci.cl>"


@pytest.mark.parametrize("path", ["/webhooks/mail", "/webhooks/whatsapp"])
async def test_a_bad_signature_returns_401(pools: Pools, path: str) -> None:
    owner_id = uuid4()
    harness = build_intake(pools, WhatsAppClient(whatsapp_service(pools)))
    harness.gmail.event = _mail_event(owner_id)

    status_code = await _post(_app(harness), path, b"{}", {"webhook-signature": "forged"})

    assert status_code == 401
    assert await harness.repository.list_for(owner_id) == []


async def test_an_unknown_mail_account_returns_202_and_stores_nothing(pools: Pools) -> None:
    harness = build_intake(pools)

    status_code = await _post(
        _app(harness), "/webhooks/mail", b"{}", {"webhook-signature": GOOD_SIGNATURE}
    )

    assert status_code == 202


async def test_a_whatsapp_document_is_stored_once(pools: Pools) -> None:
    harness = build_intake(pools, WhatsAppClient(whatsapp_service(pools)))
    owner_id, phone = await _registered_owner(whatsapp_service(pools))
    body, headers = _signed(_document_payload(phone))

    first = await _post(_app(harness), "/webhooks/whatsapp", body, headers)
    replay = await _post(_app(harness), "/webhooks/whatsapp", body, headers)
    await harness.registry.shutdown()

    assert (first, replay) == (202, 202)
    [stored] = await harness.repository.list_for(owner_id)
    assert stored.source == MessageSource.WHATSAPP
    assert stored.subject == "Cuenta luz.pdf"


async def test_a_whatsapp_batch_with_an_out_of_range_timestamp_stores_every_document(
    pools: Pools,
) -> None:
    harness = build_intake(pools, WhatsAppClient(whatsapp_service(pools)))
    owner_id, phone = await _registered_owner(whatsapp_service(pools))
    far_future = _document_payload(phone)
    far_future["message"]["timestamp"] = "99999999999999999"
    batch = {"data": [_document_payload(phone), far_future, _document_payload(phone)]}

    status_code = await _post(_app(harness), "/webhooks/whatsapp", *_signed(batch))
    await harness.registry.shutdown()

    assert status_code == 202
    assert len(await harness.repository.list_for(owner_id)) == 3
