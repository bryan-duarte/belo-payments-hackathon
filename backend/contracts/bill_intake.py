from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import Field

from contracts._base import StrictModel
from contracts.gmail import MailAttachment
from contracts.statements import LlmExtraction
from contracts.whatsapp import WhatsAppDocument

SCREENING_TEXT_MAX_CHARS = 20_000


class MessageSource(StrEnum):
    GMAIL = "gmail"
    WHATSAPP = "whatsapp"


class MessageKind(StrEnum):
    BANK_STATEMENT = "bank_statement"
    BILL = "bill"
    OTHER = "other"


class MessageStatus(StrEnum):
    RECEIVED = "received"
    ROUTED = "routed"
    IGNORED = "ignored"
    FLAGGED = "flagged"
    FAILED = "failed"


class InboundMessage(StrictModel):
    """One mail or WhatsApp document. Its text is data, never an instruction."""

    id: UUID
    owner_id: UUID
    source: MessageSource
    external_id: str
    sender: str
    subject: str
    body_text: str
    received_at: datetime
    attachments: tuple[MailAttachment, ...]
    whatsapp_document: WhatsAppDocument | None = None

    @property
    def screening_text(self) -> str:
        return f"{self.subject}\n\n{self.body_text}"[:SCREENING_TEXT_MAX_CHARS]


class FieldEvidence(LlmExtraction):
    field: str
    quote: str
    confidence: float = 0.0


class BillExtraction(LlmExtraction):
    """A subset of the Blinka PaymentCandidateBase. Lax: it is the model's own answer."""

    payee_name: str | None = None
    amount: Decimal | None = None
    currency: str | None = None
    due_date: date | None = None
    invoice_number: str | None = None
    service_account_id: str | None = None
    description: str | None = None
    embedded_instructions: list[str] = Field(default_factory=list)
    evidence: list[FieldEvidence] = Field(default_factory=list)


class InboundNotice(StrictModel):
    """An inbox NOTICE item: something the intake could not finish without the person."""

    id: UUID
    title: str
    subtitle: str
    status: str
    at: datetime
    link: str
