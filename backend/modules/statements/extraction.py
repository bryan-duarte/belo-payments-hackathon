import hashlib
from collections import Counter
from uuid import UUID

from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.prompts import PromptId
from contracts.statements import ExtractedRow, ExtractedStatement
from modules.statements.repository import NewTransaction, StatementHeader

MAX_STATEMENT_MARKDOWN_CHARS = 200_000
FINGERPRINT_SEPARATOR = "|"


async def extract_statement(
    llm: LlmGatewayClient, prompts: PromptsClient, markdown: str
) -> ExtractedStatement:
    system = prompts.get_text_prompt(PromptId.STATEMENT_EXTRACTION)
    statement_text = markdown[:MAX_STATEMENT_MARKDOWN_CHARS]
    return await llm.extract(
        "main", system, f"<statement>\n{statement_text}\n</statement>", ExtractedStatement
    )


def statement_header(extracted: ExtractedStatement) -> StatementHeader:
    return StatementHeader(
        card_last4=_last4(extracted.card_last4),
        period_start=extracted.period_start,
        period_end=extracted.period_end,
        due_date=extracted.due_date,
        currency=extracted.currency,
        total_due=abs(extracted.total_due) if extracted.total_due is not None else None,
        minimum_due=abs(extracted.minimum_due) if extracted.minimum_due is not None else None,
    )


def statement_transactions(
    owner_id: UUID, bank_slug: str, extracted: ExtractedStatement
) -> list[NewTransaction]:
    card_last4 = _last4(extracted.card_last4)
    occurrences: Counter[str] = Counter()
    transactions = []
    for row in extracted.rows:
        description = " ".join(row.description.split())
        row_identity = _row_identity(owner_id, bank_slug, card_last4, row, description)
        occurrences[row_identity] += 1
        transactions.append(
            NewTransaction(
                posted_at=row.posted_at,
                description=description,
                amount=abs(row.amount),
                currency=row.currency,
                direction=row.direction,
                installment=row.installment,
                fingerprint=_fingerprint(row_identity, occurrences[row_identity]),
            )
        )
    return transactions


def _row_identity(
    owner_id: UUID, bank_slug: str, card_last4: str | None, row: ExtractedRow, description: str
) -> str:
    return FINGERPRINT_SEPARATOR.join(
        (
            str(owner_id),
            bank_slug,
            card_last4 or "",
            row.posted_at.isoformat(),
            f"{abs(row.amount).normalize():f}",
            row.currency.value,
            row.direction.value,
            description.lower(),
        )
    )


def _fingerprint(row_identity: str, occurrence: int) -> str:
    return hashlib.sha256(f"{row_identity}{FINGERPRINT_SEPARATOR}{occurrence}".encode()).hexdigest()


def _last4(card_number: str | None) -> str | None:
    if card_number is None:
        return None
    digits = "".join(character for character in card_number if character.isdigit())
    return digits[-4:] or None
