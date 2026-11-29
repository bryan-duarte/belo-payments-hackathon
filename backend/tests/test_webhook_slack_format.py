"""Pure rendering tests for the Slack Block Kit body: no database, no network."""

import json
from uuid import uuid4

from contracts.events import DomainEventType
from contracts.webhooks import WEBHOOK_TEST_EVENT_TYPE, WebhookFormat
from modules.webhooks import formatting

CONSOLE_URL = "https://app.kalendium.cl/"
OCCURRED_AT = "2026-11-29T15:49:39.556572+00:00"
OCCURRED_UNIX = 1795967379


def _render(event_type: str, payload: dict[str, object], console_url: str | None = CONSOLE_URL):
    event: dict[str, object] = {
        "event_id": str(uuid4()),
        "type": event_type,
        "owner_id": str(uuid4()),
        "subject_id": None,
        "summary": "Resumen del evento",
        "payload": payload,
        "occurred_at": OCCURRED_AT,
    }
    raw = formatting.render_body(WebhookFormat.SLACK, uuid4(), event, console_url)
    return json.loads(raw)


def _block(body: dict, block_type: str) -> dict:
    return next(block for block in body["blocks"] if block["type"] == block_type)


def test_pending_approval_shows_amount_payee_and_a_primary_approve_button() -> None:
    body = _render(
        DomainEventType.OPERATION_PENDING_APPROVAL,
        {"amount": "189990", "currency": "CLP", "counterparty": "Entel", "account_id": "acc_clp"},
    )
    assert body["blocks"][0]["text"]["text"] == ":raising_hand: Pago esperando tu aprobación"
    assert _block(body, "section")["text"]["text"] == "Resumen del evento"
    fields = [field["text"] for field in body["blocks"][2]["fields"]]
    assert fields == ["*Monto*\n$189.990 CLP", "*Destinatario*\nEntel", "*Cuenta*\nBelo en CLP"]
    button = _block(body, "actions")["elements"][0]
    assert button["text"]["text"] == "Revisar y aprobar"
    assert button["style"] == "primary"
    assert button["url"] == "https://app.kalendium.cl/approvals"


def test_footer_uses_slack_date_token_so_each_reader_sees_local_time() -> None:
    footer = _block(_render(DomainEventType.RUN_COMPLETED, {}), "context")["elements"][0]["text"]
    assert footer == (
        f"Kalendium · <!date^{OCCURRED_UNIX}^{{date_short_pretty}} · {{time}}|29-11-2026 15:49 UTC>"
    )


def test_statement_ingested_names_the_bank_and_counts() -> None:
    body = _render(
        DomainEventType.STATEMENT_INGESTED,
        {"bank_slug": "bci", "row_count": 42, "inserted_count": 40},
    )
    fields = [field["text"] for field in body["blocks"][2]["fields"]]
    assert fields == ["*Banco*\nBCI", "*Movimientos leídos*\n42", "*Movimientos nuevos*\n40"]
    assert _block(body, "actions")["elements"][0]["url"] == "https://app.kalendium.cl/memories"


def test_other_buttons_are_plain_and_say_open_in_kalendium() -> None:
    button = _block(_render(DomainEventType.BILL_DETECTED, {}), "actions")["elements"][0]
    assert button["text"]["text"] == "Abrir en Kalendium"
    assert "style" not in button


def test_without_console_url_there_is_no_button_and_empty_facts_are_dropped() -> None:
    body = _render(DomainEventType.POLICY_UPDATED, {"version": None}, console_url=None)
    assert [block["type"] for block in body["blocks"]] == ["header", "section", "context"]


def test_test_event_is_branded_kalendium() -> None:
    body = _render(WEBHOOK_TEST_EVENT_TYPE, {})
    assert body["blocks"][0]["text"]["text"] == ":wave: Prueba de webhook de Kalendium"


def test_every_event_type_has_a_spanish_label() -> None:
    for event_type in DomainEventType:
        assert formatting.event_label(event_type) != event_type.value


def test_suggestion_shows_detail_full_width_and_warning_priority() -> None:
    body = _render(
        DomainEventType.SUGGESTION_CREATED,
        {"severity": "warning", "insight": "Netflix te cobró **dos veces** el 7 de noviembre."},
    )
    sections = [block for block in body["blocks"] if block["type"] == "section"]
    assert sections[1]["text"]["text"] == "Netflix te cobró *dos veces* el 7 de noviembre."
    assert [field["text"] for field in sections[2]["fields"]] == ["*Prioridad*\nMedia"]


def test_agent_markdown_becomes_slack_mrkdwn() -> None:
    event_summary = (
        "La mejor oferta es el **Black Friday de LATAM**, ver [la promo](https://latam.com/bf)."
    )
    event: dict[str, object] = {
        "event_id": str(uuid4()),
        "type": DomainEventType.RUN_COMPLETED,
        "owner_id": str(uuid4()),
        "subject_id": None,
        "summary": event_summary,
        "payload": {},
        "occurred_at": OCCURRED_AT,
    }
    body = json.loads(formatting.render_body(WebhookFormat.SLACK, uuid4(), event, CONSOLE_URL))
    assert _block(body, "section")["text"]["text"] == (
        "La mejor oferta es el *Black Friday de LATAM*, ver <https://latam.com/bf|la promo>."
    )
