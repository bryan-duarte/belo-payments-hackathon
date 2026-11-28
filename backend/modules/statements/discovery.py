import asyncio
from pathlib import PurePath

from clients.decisions import DecisionsClient
from contracts.decisions import ChoiceOption, ChoiceQuestion, DecisionInput
from contracts.gmail import MailAttachment, MailMessage
from core.logging_config import get_logger
from modules.statements.banks import KnownBank

logger = get_logger(__name__)

DAYS_PER_MONTH = 31
BODY_EXCERPT_CHARS = 1_500
STATEMENT_KIND = "bank_statement"
EMAIL_KIND_QUESTION = "email_kind"
MIN_STATEMENT_CONFIDENCE = 0.6
PDF_EXTENSION = ".pdf"
PDF_MIME_TYPE = "application/pdf"
EMAIL_KIND_DECISION = ChoiceQuestion(
    name=EMAIL_KIND_QUESTION,
    instructions=(
        "Classify the email a bank sent. bank_statement is a periodic account or credit card "
        "statement (estado de cuenta, cartola) with the statement attached as a PDF."
    ),
    choices=[
        ChoiceOption(value=STATEMENT_KIND, description="A periodic account or card statement."),
        ChoiceOption(value="bill", description="A bill or invoice to pay for a service."),
        ChoiceOption(value="promotion", description="Marketing, offers or newsletters."),
        ChoiceOption(value="other", description="Anything else."),
    ],
)


def gmail_query(bank: KnownBank, months: int) -> str:
    newer_than = f"newer_than:{months * DAYS_PER_MONTH}d"
    if bank.sender_domains:
        senders = " OR ".join(bank.sender_domains)
        return f"from:({senders}) has:attachment filename:pdf {newer_than}"
    subject_words = " OR ".join(f'"{word}"' for word in bank.subject_words)
    return (
        f'"{bank.display_name}" subject:({subject_words}) has:attachment filename:pdf {newer_than}'
    )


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
        return _subject_names_a_statement(bank, message.subject)
    return answers.choice(EMAIL_KIND_QUESTION, MIN_STATEMENT_CONFIDENCE) == STATEMENT_KIND


def _subject_names_a_statement(bank: KnownBank, subject: str) -> bool:
    lowered_subject = subject.lower()
    return any(word in lowered_subject for word in bank.subject_words)
