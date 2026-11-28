import hashlib
import re
import unicodedata
from datetime import date
from decimal import Decimal
from uuid import UUID

from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.bill_intake import BillExtraction, InboundMessage
from contracts.calendar import BillDraft
from contracts.money import Currency, Money
from contracts.prompts import PromptId
from modules.bill_intake.errors import BillExtractionError

MAX_BODY_CHARS = 20_000
MAX_ATTACHMENT_CHARS = 60_000
FINGERPRINT_SEPARATOR = "|"
DUE_DATE_PREFIX = "due:"
NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")
NON_IDENTIFIER_CHARACTERS = re.compile(r"[^0-9A-Za-z]")
LEGAL_SUFFIX_WORDS = frozenset(
    {"spa", "sa", "ltda", "llc", "inc", "corp", "sas", "eirl", "gmbh", "s", "a"}
)


async def extract_bill(
    llm: LlmGatewayClient, prompts: PromptsClient, message: InboundMessage, attachment_text: str
) -> BillExtraction:
    system = prompts.get_text_prompt(PromptId.BILL_EXTRACTION)
    user_content = (
        f"<sender>{message.sender}</sender>\n"
        f"<subject>{message.subject}</subject>\n"
        f"<message_body>\n{message.body_text[:MAX_BODY_CHARS]}\n</message_body>\n"
        f"<attachment>\n{attachment_text[:MAX_ATTACHMENT_CHARS]}\n</attachment>"
    )
    return await llm.extract("main", system, user_content, BillExtraction)


def bill_draft(message: InboundMessage, bill: BillExtraction) -> BillDraft:
    payee = " ".join((bill.payee_name or "").split())
    if not payee or bill.amount is None or bill.due_date is None:
        raise BillExtractionError("the bill has no payee, amount or due date")
    currency = _currency(bill.currency)
    amount = abs(bill.amount)
    invoice_number = _canonical_identifier(bill.invoice_number)
    return BillDraft(
        payee=payee,
        amount=Money(amount=amount, currency=currency),
        due_date=bill.due_date,
        reference=bill.invoice_number,
        source_ref=message.external_id,
        fingerprint=bill_fingerprint(
            message.owner_id, normalize_name(payee), invoice_number, bill.due_date, amount, currency
        ),
        details={
            "channel": message.source.value,
            "message_id": str(message.id),
            "sender": message.sender,
            "description": bill.description,
            "service_account_id": bill.service_account_id,
        },
    )


def bill_fingerprint(
    owner_id: UUID,
    payee_key: str,
    invoice_number: str | None,
    due_date: date,
    amount: Decimal,
    currency: Currency,
) -> str:
    """The Blinka rule: one bill is one payee, number (or due date), amount and currency."""
    number_part = invoice_number or f"{DUE_DATE_PREFIX}{due_date.isoformat()}"
    parts = (str(owner_id), payee_key, number_part, f"{amount:.2f}", currency.value)
    return hashlib.sha256(FINGERPRINT_SEPARATOR.join(parts).encode()).hexdigest()


def normalize_name(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().casefold()
    words = NON_ALPHANUMERIC.sub(" ", folded).split()
    while len(words) > 1 and words[-1] in LEGAL_SUFFIX_WORDS:
        words.pop()
    return " ".join(words)


def _canonical_identifier(value: str | None) -> str | None:
    if not value:
        return None
    return NON_IDENTIFIER_CHARACTERS.sub("", value).upper() or None


def _currency(code: str | None) -> Currency:
    try:
        return Currency((code or "").strip().upper())
    except ValueError:
        raise BillExtractionError(f"unsupported bill currency {code!r}") from None
