"""A simulated Gmail for demo accounts. It answers the same Composio tools as the real one.

Nothing leaves the server: searches return the demo persona's statement emails and each
attachment is rendered on the fly. Message ids carry what the message is, so no state is kept.
"""

import re
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from core.logging_config import get_logger
from modules.demo_mode import pdfs
from modules.demo_mode.bills import demo_bills
from modules.demo_mode.errors import DemoModeError
from modules.demo_mode.persona import DEMO_EMAIL, Statement, build_statements

logger = get_logger(__name__)

DEMO_ACCOUNT_PREFIX = "demo_"
DEMO_FILE_SCHEME = "demo://"
STATEMENT_PREFIX = "demo-stmt-"
BILL_PREFIX = "demo-bill-"
SANTIAGO = ZoneInfo("America/Santiago")
DELIVERY_TIME = time(9, 12)
AFTER_PATTERN = re.compile(r"after:(\d{4})/(\d{1,2})/(\d{1,2})")

SENDERS = {
    "bci_card": ("Bci", "bci@eeccvirtual.cl"),
    "cmr_card": ("CMR Falabella", "estadodecuenta@cmr.cl"),
    "falabella_account": ("Banco Falabella", "cartoladigital@bancofalabella.cl"),
}
SEARCH_WORDS = {
    "bci_card": ("bci", "eeccvirtual.cl"),
    "cmr_card": ("falabella", "cmr", "cmr.cl"),
    "falabella_account": ("falabella", "bancofalabella.cl"),
}


def is_demo_account(connected_account_id: str) -> bool:
    return connected_account_id.startswith(DEMO_ACCOUNT_PREFIX)


def demo_today() -> date:
    return datetime.now(SANTIAGO).date()


@lru_cache(maxsize=4)
def _statements(today: date) -> tuple[Statement, ...]:
    return tuple(build_statements(today))


class DemoMailbox:
    """Speaks the GmailProvider protocol for connected accounts that start with `demo_`."""

    def __init__(self, console_url: str) -> None:
        self._console_url = console_url.rstrip("/")

    async def link(self, user_id: str, auth_config_id: str, callback_url: str) -> tuple[str, str]:
        connected_account_id = f"{DEMO_ACCOUNT_PREFIX}{user_id.replace('-', '')}"
        consent_url = f"{self._console_url}/demo/gmail?connected_account_id={connected_account_id}"
        return connected_account_id, consent_url

    async def account_status(self, connected_account_id: str) -> str:
        return "ACTIVE"

    async def create_trigger(self, user_id: str, connected_account_id: str, label: str) -> str:
        return f"{DEMO_ACCOUNT_PREFIX}trigger"

    async def delete_account(self, connected_account_id: str) -> None:
        return None

    async def execute(
        self, slug: str, arguments: dict[str, Any], user_id: str, connected_account_id: str
    ) -> dict[str, Any]:
        match slug:
            case "GMAIL_GET_PROFILE":
                return {"response_data": {"emailAddress": DEMO_EMAIL}}
            case "GMAIL_FETCH_EMAILS":
                found = self._search(str(arguments.get("query", "")))
                return {"messages": found}
            case "GMAIL_FETCH_MESSAGE_BY_MESSAGE_ID":
                return message_payload(str(arguments.get("message_id", "")))
            case "GMAIL_GET_ATTACHMENT":
                return {"s3url": f"{DEMO_FILE_SCHEME}{arguments.get('message_id', '')}"}
        raise DemoModeError(f"the demo mailbox does not support {slug}")

    async def fetch_file(self, url: str, max_bytes: int) -> bytes:
        return demo_file(url.removeprefix(DEMO_FILE_SCHEME))

    async def parse_webhook(
        self, body: bytes, headers: dict[str, str], secret: str
    ) -> dict[str, Any]:
        raise DemoModeError("demo mail never arrives by webhook")

    async def read_only_mcp(self, user_id: str) -> tuple[str, dict[str, str]]:
        raise DemoModeError("the demo mailbox has no MCP server")

    def _search(self, query: str) -> list[dict[str, Any]]:
        lowered = query.lower()
        since = _after(lowered)
        matches = []
        for statement in _statements(demo_today()):
            if since is not None and statement.period_end < since:
                continue
            if any(word in lowered for word in SEARCH_WORDS[statement.product]):
                matches.append(_statement_payload(statement))
        logger.info("demo_mailbox_searched", found=len(matches))
        return matches


def message_payload(message_id: str) -> dict[str, Any]:
    if message_id.startswith(STATEMENT_PREFIX):
        return _statement_payload(_statement(message_id))
    if message_id.startswith(BILL_PREFIX):
        return bill_payload(message_id)
    raise DemoModeError("unknown demo message")


def demo_file(message_id: str) -> bytes:
    """The PDF attached to a demo message."""
    if message_id.startswith(STATEMENT_PREFIX):
        return pdfs.statement_pdf(_statement(message_id))
    if message_id.startswith(BILL_PREFIX):
        return pdfs.bill_pdf(_bill(bill_key_of(message_id)), bill_number(message_id))
    raise DemoModeError("unknown demo file")


def bill_message_id(bill_key: str) -> str:
    """Unique per delivery, so the same bill can arrive again on another try."""
    return f"{BILL_PREFIX}{bill_key}-{uuid4().hex[:8]}"


def bill_number(message_id: str) -> str:
    """Each delivery is a new bill with its own number, so it is a new payment, not a copy."""
    return str(int(message_id.rsplit("-", 1)[1], 16) % 10**6).zfill(6)


def bill_key_of(message_id: str) -> str:
    return message_id.removeprefix(BILL_PREFIX).rsplit("-", 1)[0]


def bill_payload(message_id: str) -> dict[str, Any]:
    bill = _bill(bill_key_of(message_id))
    return {
        "messageId": message_id,
        "threadId": message_id,
        "sender": f"{bill.sender_name} <{bill.sender_email}>",
        "subject": f"Tu boleta de {bill.company} ya está disponible",
        "messageText": (
            f"Hola Camila, adjuntamos tu boleta de {bill.service.lower()} de {bill.company}. "
            f"Total a pagar {pdfs.clp(bill.amount)}, vence el {bill.due:%d/%m/%Y}. "
            f"Número de cliente {bill.client_number}. Boleta N° {bill_number(message_id)}."
        ),
        "messageTimestamp": _millis(datetime.now(UTC)),
        "attachmentList": [
            {
                "attachmentId": f"att-{bill.key}",
                "filename": bill.filename,
                "mimeType": "application/pdf",
            }
        ],
    }


def _statement_payload(statement: Statement) -> dict[str, Any]:
    sender_name, sender_email = SENDERS[statement.product]
    message_id = f"{STATEMENT_PREFIX}{statement.product}-{statement.period_end:%Y%m%d}"
    delivered = datetime.combine(
        statement.period_end + timedelta(days=1), DELIVERY_TIME, tzinfo=SANTIAGO
    )
    return {
        "messageId": message_id,
        "threadId": message_id,
        "sender": f"{sender_name} <{sender_email}>",
        "subject": _subject(statement),
        "messageText": _body(statement),
        "messageTimestamp": _millis(delivered),
        "attachmentList": [
            {
                "attachmentId": f"att-{message_id}",
                "filename": pdfs.statement_filename(statement),
                "mimeType": "application/pdf",
            }
        ],
    }


def _subject(statement: Statement) -> str:
    match statement.product:
        case "bci_card":
            return "Bci: tu Estado de Cuenta de Tarjeta de Crédito está disponible"
        case "cmr_card":
            return f"Tu Estado de Cuenta CMR de {statement.period_end:%m/%Y}"
        case _:
            return f"Cartola de tu Cuenta Corriente Banco Falabella {statement.period_end:%m/%Y}"


def _body(statement: Statement) -> str:
    if statement.product == "bci_card":
        return (
            "Estimada Camila, adjuntamos el estado de cuenta de tu tarjeta Visa terminada en "
            f"{statement.card_last4}. Lo encontrarás adjunto en PDF."
        )
    if statement.product == "cmr_card":
        return (
            "Hola Camila, ya está disponible el estado de cuenta de tu tarjeta CMR Mastercard "
            f"terminada en {statement.card_last4}. Lo encontrarás adjunto en PDF."
        )
    return (
        "Hola Camila, te enviamos la cartola mensual de tu cuenta corriente. "
        "La encontrarás adjunta en PDF."
    )


def _statement(message_id: str) -> Statement:
    for statement in _statements(demo_today()):
        if message_id == f"{STATEMENT_PREFIX}{statement.product}-{statement.period_end:%Y%m%d}":
            return statement
    raise DemoModeError("unknown demo statement")


def _bill(bill_key: str) -> pdfs.Bill:
    bills = demo_bills(demo_today())
    if bill_key not in bills:
        raise DemoModeError("unknown demo bill")
    return bills[bill_key]


def _after(query: str) -> date | None:
    found = AFTER_PATTERN.search(query)
    if found is None:
        return None
    year, month, day = (int(part) for part in found.groups())
    return date(year, month, day)


def _millis(moment: datetime) -> str:
    return str(int(moment.timestamp() * 1000))
