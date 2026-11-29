from collections.abc import Awaitable, Callable
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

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
MAX_UPLOAD_FILES = 24
MAX_UPLOAD_BANKS = 5
BANK_PASSWORD_MAX_LENGTH = 128
"""In a statement.ingested payload: true when no flow reads the statement afterwards."""


class StatementSource(StrEnum):
    GMAIL = "gmail"
    UPLOAD = "upload"
    WHATSAPP = "whatsapp"


class BankRef(StrictModel):
    slug: str
    display_name: str


class SenderPasswordHint(StrictModel):
    """What one sender of a bank says about the PDF password. Never the password itself."""

    sender: str
    sender_name: str | None
    rule: str | None
    expected_format: str | None


class BankProfileView(ApiModel):
    slug: str
    display_name: str
    has_password: bool
    password_hint: str | None
    password_hints: list[SenderPasswordHint] = Field(default_factory=list)


class PasswordHint(StrictModel):
    rule: str | None
    expected_format: str | None


class StatementUpload(StrictModel):
    bank_name: str
    filename: str
    content: bytes


class BankPasswordAnswer(ApiModel):
    password: SecretStr = Field(min_length=1, max_length=BANK_PASSWORD_MAX_LENGTH)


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
    sender: str | None = None


class StatementProgress(StrictModel):
    statement_id: UUID
    bank_slug: str
    status: StatementStatus


StatementProgressHandler = Callable[[StatementProgress], Awaitable[None]]


class TransactionSource(StrEnum):
    """Where a ledger row came from. Every row of the user's history carries one."""

    STATEMENT = "statement"
    BELO = "belo"


BELO_BANK_SLUG = "belo"


class LedgerTransaction(ApiModel):
    """One row of the user's transaction history, whatever its source."""

    id: UUID
    source: TransactionSource
    source_ref: str | None
    statement_id: UUID | None
    bank_slug: str
    account_ref: str | None
    card_last4: str | None
    posted_at: date
    description: str
    amount: Money
    direction: TransactionDirection
    installment: str | None
    category: str | None


class TransactionQuery(StrictModel):
    """Filters for the history. Every filter is optional and they combine with AND."""

    since: date | None = None
    until: date | None = None
    text: str | None = None
    source: TransactionSource | None = None
    direction: TransactionDirection | None = None
    bank_slug: str | None = None
    currency: Currency | None = None
    min_amount: Decimal | None = None
    max_amount: Decimal | None = None
    statement_id: UUID | None = None
    limit: int = 200


class TransactionTotal(ApiModel):
    currency: Currency
    direction: TransactionDirection
    amount: Decimal
    count: int


class DescriptionTotal(ApiModel):
    description: str
    currency: Currency
    amount: Decimal
    count: int


class SourceCount(ApiModel):
    source: TransactionSource
    count: int


class TransactionSearch(ApiModel):
    """The matching rows (newest first, capped at the limit) and totals over all matches."""

    transactions: list[LedgerTransaction]
    matched_count: int
    first_date: date | None
    last_date: date | None
    totals: list[TransactionTotal]
    top_descriptions: list[DescriptionTotal]
    sources: list[SourceCount]


class StatementDetail(ApiModel):
    statement: StatementView
    bank_name: str
    period_start: date | None
    received_at: datetime | None
    has_pdf: bool
    transactions: list[LedgerTransaction]


class ExternalTransaction(StrictModel):
    """A row from a source other than a statement, ready to store in the ledger."""

    source: TransactionSource
    source_ref: str
    account_ref: str | None
    posted_at: date
    description: str
    amount: Money
    direction: TransactionDirection
    category: str | None


class StatementPdf(StrictModel):
    """`is_locked` is true when the PDF still needs the bank password to open."""

    content: bytes
    filename: str
    is_locked: bool


class StatementUploadReceipt(ApiModel):
    statements: list[StatementView]
    rejected: list[str]
