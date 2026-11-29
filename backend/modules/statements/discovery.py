import asyncio
import calendar
from datetime import date
from pathlib import PurePath

from clients.decisions import DecisionsClient
from contracts.decisions import ChoiceOption, ChoiceQuestion, DecisionInput
from contracts.gmail import MailAttachment, MailMessage
from core.logging_config import get_logger
from modules.statements.banks import KnownBank, search_names

logger = get_logger(__name__)

MONTHS_PER_YEAR = 12
BODY_EXCERPT_CHARS = 1_500
STATEMENT_KIND = "bank_statement"
EMAIL_KIND_QUESTION = "email_kind"
MIN_STATEMENT_CONFIDENCE = 0.6
PDF_EXTENSION = ".pdf"
PDF_MIME_TYPE = "application/pdf"
PDF_FILTER = "has:attachment filename:pdf"
# How banks name a statement in the subject or body, from Chile to Brazil, the USA and
# Quebec. Gmail matches whole words, so plurals are listed on their own.
STATEMENT_TERMS = (
    "estado de cuenta",
    "estados de cuenta",
    "eecc",
    "cartola",
    "cartolas",
    "resumen de cuenta",
    "resumen de tarjeta",
    "extracto",
    "extractos",
    "fatura",
    "statement",
    "statements",
    "e-statement",
    "estatement",
    "releve",
    "relevé",
)
EMAIL_KIND_DECISION = ChoiceQuestion(
    name=EMAIL_KIND_QUESTION,
    instructions=(
        "Clasifica el correo que pudo enviar el banco indicado. bank_statement es un estado de "
        "cuenta periódico de una cuenta o tarjeta de ese banco (estado de cuenta, EECC, cartola, "
        "resumen, extracto, fatura, statement) con el estado adjunto en PDF, aunque el PDF "
        "tenga clave o un nombre genérico. Si el estado de cuenta es de otro banco, elige other."
    ),
    choices=[
        ChoiceOption(
            value=STATEMENT_KIND,
            description="Un estado de cuenta periódico de una cuenta o tarjeta.",
        ),
        ChoiceOption(value="bill", description="Una boleta o factura por pagar de un servicio."),
        ChoiceOption(value="promotion", description="Publicidad, ofertas o newsletters."),
        ChoiceOption(value="other", description="Cualquier otra cosa."),
    ],
)


def window_start(today: date, months: int) -> date:
    """The same day `months` calendar months ago (clamped to the month's last day)."""
    month_index = today.year * MONTHS_PER_YEAR + today.month - 1 - months
    year, month = divmod(month_index, MONTHS_PER_YEAR)
    day = min(today.day, calendar.monthrange(year, month + 1)[1])
    return date(year, month + 1, day)


def gmail_queries(bank: KnownBank, since: date) -> list[str]:
    """Gmail searches for one bank's statements, run together and merged.

    There is no cap on how many statements are found: the date is the only limit.
    The bank's known senders are only a hint: the name search finds statements sent from
    an address we don't know, and it is the only search for a bank outside the catalog.
    """
    window = f"after:{since:%Y/%m/%d}"
    names = _any_of(search_names(bank))
    queries = [f"{names} {_any_of(STATEMENT_TERMS)} {PDF_FILTER} {window}"]
    if bank.sender_domains:
        senders = " OR ".join(bank.sender_domains)
        queries.insert(0, f"from:({senders}) {PDF_FILTER} {window}")
    return queries


def merged(message_lists: list[list[MailMessage]]) -> list[MailMessage]:
    unique = {message.message_id: message for messages in message_lists for message in messages}
    return list(unique.values())


def needs_full_message(message: MailMessage) -> bool:
    """A light search result can miss the attachment list or the body."""
    return not message.attachments or not message.body_text.strip()


def statement_pdf(message: MailMessage) -> MailAttachment | None:
    for attachment in message.attachments:
        is_pdf = (
            PurePath(attachment.filename).suffix.lower() == PDF_EXTENSION
            or attachment.mime_type == PDF_MIME_TYPE
        )
        if is_pdf:
            return attachment
    return None


async def statement_messages(
    decisions: DecisionsClient, bank: KnownBank, messages: list[MailMessage]
) -> list[MailMessage]:
    with_pdf = [message for message in messages if statement_pdf(message) is not None]
    is_statement = await asyncio.gather(
        *(_is_statement(decisions, bank, message) for message in with_pdf)
    )
    kept = [message for message, keep in zip(with_pdf, is_statement, strict=True) if keep]
    logger.info("statements_classified", bank=bank.slug, searched=len(messages), kept=len(kept))
    return sorted(kept, key=lambda message: message.received_at, reverse=True)


async def _is_statement(decisions: DecisionsClient, bank: KnownBank, message: MailMessage) -> bool:
    decision_input = DecisionInput(
        data={
            "bank": bank.display_name,
            "sender": message.sender,
            "subject": message.subject,
            "body_excerpt": message.body_text[:BODY_EXCERPT_CHARS],
            "attachments": [attachment.filename for attachment in message.attachments],
        }
    )
    try:
        answers = await decisions.ask(decision_input, [EMAIL_KIND_DECISION])
    except Exception:
        logger.warning("email_kind_fallback", bank=bank.slug, exc_info=True)
        return _names_a_statement(message)
    return answers.choice(EMAIL_KIND_QUESTION, MIN_STATEMENT_CONFIDENCE) == STATEMENT_KIND


def _names_a_statement(message: MailMessage) -> bool:
    """The check used when the classifier is down: the subject or a PDF name says statement
    ("EECCvirtual.pdf", "Estado de Cuenta CMR_112026.pdf")."""
    names = [message.subject, *(attachment.filename for attachment in message.attachments)]
    lowered = " ".join(names).lower()
    return any(term in lowered for term in STATEMENT_TERMS)


def _any_of(terms: tuple[str, ...]) -> str:
    quoted = [f'"{term}"' if " " in term or "-" in term else term for term in terms]
    return f"({' OR '.join(quoted)})"
