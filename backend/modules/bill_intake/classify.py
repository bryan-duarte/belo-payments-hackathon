import re
import unicodedata
from dataclasses import dataclass
from email.utils import parseaddr

from clients.decisions import DecisionsClient
from contracts.bill_intake import InboundMessage, MessageKind, MessageSource
from contracts.decisions import ChoiceAnswer, ChoiceOption, ChoiceQuestion, DecisionInput
from contracts.statements import BankProfileView
from core.logging_config import get_logger
from modules.bill_intake.documents import pdf_attachment

logger = get_logger(__name__)

MESSAGE_KIND_QUESTION = "message_kind"
MIN_KIND_CONFIDENCE = 0.6
BODY_EXCERPT_CHARS = 1_500
MIN_BANK_KEY_CHARS = 3
NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")
MESSAGE_KIND_DECISION = ChoiceQuestion(
    name=MESSAGE_KIND_QUESTION,
    instructions=(
        "Clasifica un mensaje que una persona recibió por correo o WhatsApp. bank_statement "
        "es un estado de cuenta periódico de una cuenta bancaria o tarjeta de crédito (estado de "
        "cuenta, cartola). bill es una boleta o factura que la persona debe pagar por un "
        "servicio: luz, agua, gas, teléfono, internet, arriendo, seguro, colegio, una "
        "suscripción. other es cualquier otra cosa, como publicidad, comprobantes de un pago ya "
        "hecho o mensajes personales."
    ),
    choices=[
        ChoiceOption(
            value=MessageKind.BANK_STATEMENT.value,
            description="Un estado de cuenta bancario periódico.",
        ),
        ChoiceOption(value=MessageKind.BILL.value, description="Una boleta o factura por pagar."),
        ChoiceOption(value=MessageKind.OTHER.value, description="Cualquier otra cosa."),
    ],
)


@dataclass(frozen=True)
class Classification:
    kind: MessageKind
    confidence: float | None
    bank_slug: str | None


async def classify(
    decisions: DecisionsClient,
    banks: list[BankProfileView],
    message: InboundMessage,
    attachment_text: str | None = None,
) -> Classification:
    bank_slug = matching_bank(banks, message)
    decision_input = DecisionInput(
        data={
            "channel": message.source.value,
            "sender": message.sender,
            "subject": message.subject,
            "body_excerpt": message.body_text[:BODY_EXCERPT_CHARS],
            "attachments": [attachment.filename for attachment in message.attachments],
            "attachment_excerpt": (attachment_text or "")[:BODY_EXCERPT_CHARS],
        }
    )
    try:
        answers = await decisions.ask(decision_input, [MESSAGE_KIND_DECISION])
    except Exception:
        logger.warning("message_kind_fallback", message_id=str(message.id), exc_info=True)
        return _fallback(message, bank_slug)
    answer = answers.answers.get(MESSAGE_KIND_QUESTION)
    if not isinstance(answer, ChoiceAnswer):
        return Classification(kind=MessageKind.OTHER, confidence=None, bank_slug=bank_slug)
    is_confident = answer.confidence >= MIN_KIND_CONFIDENCE
    kind = MessageKind(answer.choice) if is_confident else MessageKind.OTHER
    return Classification(kind=kind, confidence=answer.confidence, bank_slug=bank_slug)


def matching_bank(banks: list[BankProfileView], message: InboundMessage) -> str | None:
    """Mail: the sender domain names the bank. WhatsApp: the file name or caption names it."""
    if message.source is MessageSource.GMAIL:
        haystack = _sender_domain(message.sender)
    else:
        haystack = _compact(f"{message.subject} {message.body_text}")
    for bank in banks:
        bank_keys = {_compact(bank.slug), _compact(bank.display_name)}
        if any(len(key) >= MIN_BANK_KEY_CHARS and key in haystack for key in bank_keys):
            return bank.slug
    return None


def _fallback(message: InboundMessage, bank_slug: str | None) -> Classification:
    """No Decisions API: a bank mail with a PDF is a statement, any other PDF may be a bill."""
    if pdf_attachment(message) is None:
        return Classification(kind=MessageKind.OTHER, confidence=None, bank_slug=bank_slug)
    kind = MessageKind.BANK_STATEMENT if bank_slug is not None else MessageKind.BILL
    return Classification(kind=kind, confidence=None, bank_slug=bank_slug)


def _sender_domain(sender: str) -> str:
    _, address = parseaddr(sender)
    return address.rpartition("@")[2].lower()


def _compact(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return NON_ALPHANUMERIC.sub("", folded)
