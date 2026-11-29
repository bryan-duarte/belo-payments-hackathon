from collections.abc import Awaitable, Callable
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from contracts._base import ApiModel, StrictModel
from contracts.belo import TransactionDirection
from contracts.gmail import MailAttachment
from contracts.money import Currency, Money


class StatementStatus(StrEnum):
    FOUND = "found"
    DOWNLOADED = "downloaded"
    NEEDS_PASSWORD = "needs_password"
    PARSED = "parsed"
    EXTRACTED = "extracted"
    FLAGGED = "flagged"
    FAILED = "failed"


WORKING_STATUSES = frozenset(
    {StatementStatus.FOUND, StatementStatus.DOWNLOADED, StatementStatus.PARSED}
)

STANDALONE_INGEST_KEY = "standalone"
"""In a statement.ingested payload: true when no flow reads the statement afterwards."""


class StatementSource(StrEnum):
    GMAIL = "gmail"
    UPLOAD = "upload"
    WHATSAPP = "whatsapp"


class BankRef(StrictModel):
    slug: str
    display_name: str


class BankProfileView(ApiModel):
    slug: str
    display_name: str
    has_password: bool
    password_hint: str | None


class PasswordHint(StrictModel):
    rule: str | None
    expected_format: str | None


class StatementView(ApiModel):
    id: UUID
    bank_slug: str
    status: StatementStatus
    source: StatementSource
    filename: str
    period_end: date | None
    due_date: date | None
    total_due: Money | None
    minimum_due: Money | None
    card_last4: str | None
    transaction_count: int
    error: str | None


class LlmExtraction(BaseModel):
    """Lax on purpose: the model returns dates and amounts as JSON strings and numbers."""

    model_config = ConfigDict(extra="ignore", frozen=True)


class ExtractedRow(LlmExtraction):
    posted_at: date
    description: str
    amount: Decimal
    currency: Currency
    direction: TransactionDirection
    installment: str | None = None


class ExtractedStatement(LlmExtraction):
    bank_name: str | None = None
    card_last4: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    due_date: date | None = None
    total_due: Decimal | None = None
    minimum_due: Decimal | None = None
    currency: Currency
    rows: list[ExtractedRow]


class ExtractedPasswordHint(LlmExtraction):
    rule: str | None = None
    expected_format: str | None = None


class StatementTransaction(StrictModel):
    id: UUID
    statement_id: UUID
    bank_slug: str
    card_last4: str | None
    posted_at: date
    description: str
    amount: Money
    direction: TransactionDirection
    installment: str | None


class StatementEmail(StrictModel):
    message_id: str
    bank_slug: str
    subject: str
    received_at: datetime
    attachment: MailAttachment
    hint: PasswordHint | None


class StatementProgress(StrictModel):
    statement_id: UUID
    bank_slug: str
    status: StatementStatus


StatementProgressHandler = Callable[[StatementProgress], Awaitable[None]]
