"""Slack Block Kit rendering for webhooks whose URL is a Slack incoming webhook.

Each message has a header with an emoji and the event label, the event summary, a field grid
with the facts the reader needs to act (amount, payee, bank, ...), a button that opens the
matching console page, and a footer whose time Slack shows in the reader's own time zone.
"""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

from contracts.events import DomainEventType
from contracts.money import Currency
from contracts.webhooks import WEBHOOK_TEST_EVENT_TYPE
from core.money_format import format_amount

BRAND = "Kalendium"
DEFAULT_EMOJI = ":bell:"
MAX_FIELDS = 10
MAX_FIELD_CHARS = 1900
FOOTER_DATE_FORMAT = "{date_short_pretty} · {time}"
MARKDOWN_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
MARKDOWN_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")

EVENT_EMOJIS: dict[str, str] = {
    DomainEventType.RUN_STARTED: ":robot_face:",
    DomainEventType.RUN_COMPLETED: ":white_check_mark:",
    DomainEventType.RUN_FAILED: ":x:",
    DomainEventType.RUN_STOPPED: ":octagonal_sign:",
    DomainEventType.OPERATION_PENDING_APPROVAL: ":raising_hand:",
    DomainEventType.OPERATION_EXECUTED: ":moneybag:",
    DomainEventType.OPERATION_BLOCKED: ":no_entry:",
    DomainEventType.OPERATION_REJECTED: ":no_entry_sign:",
    DomainEventType.SUGGESTION_CREATED: ":bulb:",
    DomainEventType.POLICY_UPDATED: ":scroll:",
    DomainEventType.GMAIL_CONNECTED: ":envelope:",
    DomainEventType.MESSAGE_FLAGGED: ":warning:",
    DomainEventType.STATEMENT_INGESTED: ":page_facing_up:",
    DomainEventType.MEMORY_GENERATED: ":brain:",
    DomainEventType.CALENDAR_ITEM_CREATED: ":spiral_calendar_pad:",
    DomainEventType.CALENDAR_ITEM_DUE: ":alarm_clock:",
    DomainEventType.BILL_DETECTED: ":receipt:",
    DomainEventType.BELO_ORDER_PREPARED: ":credit_card:",
    DomainEventType.BELO_ORDER_PAID: ":tada:",
    DomainEventType.ONBOARDING_COMPLETED: ":rocket:",
    WEBHOOK_TEST_EVENT_TYPE: ":wave:",
}

EVENT_PATHS: dict[str, str] = {
    DomainEventType.RUN_STARTED: "/inbox",
    DomainEventType.RUN_COMPLETED: "/inbox",
    DomainEventType.RUN_FAILED: "/inbox",
    DomainEventType.RUN_STOPPED: "/inbox",
    DomainEventType.OPERATION_PENDING_APPROVAL: "/approvals",
    DomainEventType.OPERATION_EXECUTED: "/history",
    DomainEventType.OPERATION_BLOCKED: "/history",
    DomainEventType.OPERATION_REJECTED: "/history",
    DomainEventType.SUGGESTION_CREATED: "/inbox",
    DomainEventType.POLICY_UPDATED: "/rules",
    DomainEventType.MESSAGE_FLAGGED: "/inbox",
    DomainEventType.STATEMENT_INGESTED: "/memories",
    DomainEventType.MEMORY_GENERATED: "/memories",
    DomainEventType.CALENDAR_ITEM_CREATED: "/calendar",
    DomainEventType.CALENDAR_ITEM_DUE: "/calendar",
    DomainEventType.BILL_DETECTED: "/calendar",
    DomainEventType.BELO_ORDER_PREPARED: "/calendar",
    DomainEventType.BELO_ORDER_PAID: "/calendar",
    DomainEventType.ONBOARDING_COMPLETED: "/calendar",
    WEBHOOK_TEST_EVENT_TYPE: "/webhooks",
}

APPROVE_BUTTON_LABEL = "Revisar y aprobar"
OPEN_BUTTON_LABEL = "Abrir en Kalendium"

BANK_NAMES: dict[str, str] = {
    "bci": "BCI",
    "bancoestado": "BancoEstado",
    "banco-estado": "BancoEstado",
    "santander": "Santander",
    "banco-de-chile": "Banco de Chile",
    "bancochile": "Banco de Chile",
    "falabella": "Banco Falabella",
    "banco-falabella": "Banco Falabella",
    "itau": "Itaú",
    "scotiabank": "Scotiabank",
}

SOURCE_NAMES: dict[str, str] = {
    "gmail": "Gmail",
    "whatsapp": "WhatsApp",
    "statement": "Estado de cuenta",
}

SEVERITY_NAMES: dict[str, str] = {
    "high": "Alta",
    "warning": "Media",
    "medium": "Media",
    "low": "Baja",
    "info": "Informativa",
}


def slack_body(event: dict[str, object], label: str, console_url: str | None) -> dict[str, object]:
    event_type = str(event["type"])
    summary = _mrkdwn(str(event["summary"]))
    emoji = EVENT_EMOJIS.get(event_type, DEFAULT_EMOJI)
    payload = event.get("payload")
    data = payload if isinstance(payload, dict) else {}
    facts = _facts(event_type, data)
    detail = _detail(event_type, data)
    blocks: list[dict[str, object]] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"{emoji} {label}", "emoji": True},
        },
        {"type": "section", "text": {"type": "mrkdwn", "text": summary}},
    ]
    if detail:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": detail}})
    if facts:
        blocks.append({"type": "section", "fields": [_field(name, value) for name, value in facts]})
    button = _button(event_type, console_url)
    if button is not None:
        blocks.append({"type": "actions", "elements": [button]})
    blocks.append({"type": "context", "elements": [{"type": "mrkdwn", "text": _footer(event)}]})
    return {"text": f"{label}: {summary}", "blocks": blocks}


def _mrkdwn(text: str) -> str:
    """Agent Markdown to Slack mrkdwn: **bold** to *bold*, [text](url) to <url|text>."""
    text = MARKDOWN_BOLD.sub(r"*\1*", text)
    return MARKDOWN_LINK.sub(r"<\2|\1>", text)


def _detail(event_type: str, payload: dict[str, object]) -> str:
    """Long text that reads better full width than squeezed into a field column."""
    if event_type == DomainEventType.SUGGESTION_CREATED:
        return _mrkdwn(_text(payload.get("insight")))[:MAX_FIELD_CHARS]
    return ""


def _field(name: str, value: str) -> dict[str, str]:
    return {"type": "mrkdwn", "text": f"*{name}*\n{value}"[:MAX_FIELD_CHARS]}


def _button(event_type: str, console_url: str | None) -> dict[str, object] | None:
    if not console_url:
        return None
    path = EVENT_PATHS.get(event_type)
    if path is None:
        return None
    is_approval = event_type == DomainEventType.OPERATION_PENDING_APPROVAL
    button: dict[str, object] = {
        "type": "button",
        "text": {
            "type": "plain_text",
            "text": APPROVE_BUTTON_LABEL if is_approval else OPEN_BUTTON_LABEL,
        },
        "url": f"{console_url.rstrip('/')}{path}",
    }
    if is_approval:
        button["style"] = "primary"
    return button


def _footer(event: dict[str, object]) -> str:
    occurred = _parse_time(event.get("occurred_at"))
    if occurred is None:
        return BRAND
    fallback = occurred.strftime("%d-%m-%Y %H:%M UTC")
    return f"{BRAND} · <!date^{int(occurred.timestamp())}^{FOOTER_DATE_FORMAT}|{fallback}>"


def _parse_time(raw: object) -> datetime | None:
    if isinstance(raw, datetime):
        return raw
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _facts(event_type: str, payload: dict[str, object]) -> list[tuple[str, str]]:
    match event_type:
        case (
            DomainEventType.OPERATION_PENDING_APPROVAL
            | DomainEventType.OPERATION_EXECUTED
            | DomainEventType.OPERATION_BLOCKED
            | DomainEventType.OPERATION_REJECTED
        ):
            facts = [
                ("Monto", _money(payload.get("amount"), payload.get("currency"))),
                ("Destinatario", _text(payload.get("counterparty"))),
                ("Cuenta", _account(payload.get("currency"))),
            ]
        case DomainEventType.STATEMENT_INGESTED:
            facts = [
                ("Banco", _bank(payload.get("bank_slug"))),
                ("Movimientos leídos", _text(payload.get("row_count"))),
                ("Movimientos nuevos", _text(payload.get("inserted_count"))),
            ]
        case DomainEventType.ONBOARDING_COMPLETED:
            banks = payload.get("banks")
            names = [_bank(slug) for slug in banks] if isinstance(banks, list) else []
            facts = [("Bancos", ", ".join(name for name in names if name))]
        case DomainEventType.POLICY_UPDATED:
            facts = [("Versión", _text(payload.get("version")))]
        case DomainEventType.MESSAGE_FLAGGED:
            facts = [
                ("Origen", SOURCE_NAMES.get(_text(payload.get("source")), "")),
                ("Motivo", _text(payload.get("reason"))),
            ]
        case DomainEventType.BILL_DETECTED:
            facts = [("Fecha de pago planificada", _day(payload.get("planned_date")))]
        case DomainEventType.SUGGESTION_CREATED:
            facts = [("Prioridad", SEVERITY_NAMES.get(str(payload.get("severity")), ""))]
        case _:
            facts = []
    return [(name, value) for name, value in facts if value][:MAX_FIELDS]


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _account(currency: object) -> str:
    code = _text(currency)
    return f"Belo en {code}" if code else ""


def _bank(slug: object) -> str:
    text = _text(slug)
    return BANK_NAMES.get(text.casefold(), text.replace("-", " ").title())


def _day(value: object) -> str:
    text = _text(value)
    try:
        return datetime.fromisoformat(text).strftime("%d-%m-%Y")
    except ValueError:
        return text


def _money(amount: object, currency: object) -> str:
    text = _text(amount)
    if not text:
        return ""
    try:
        code = Currency(_text(currency))
        return f"${format_amount(Decimal(text), code)} {code.value}"
    except (ValueError, InvalidOperation):
        return f"{text} {_text(currency)}".strip()
