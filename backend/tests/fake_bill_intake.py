from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from clients.calendar import CalendarClient
from clients.financial_memory import FinancialMemoryClient
from clients.prompts import PromptsClient
from clients.statements import StatementsClient
from contracts.bill_intake import BillExtraction, InboundMessage, MessageSource
from contracts.calendar import CalendarItem
from contracts.decisions import ChoiceAnswer, DecisionAnswers, DecisionInput, DecisionQuestion
from contracts.financial_memory import FinancialProfile, GenerationMode
from contracts.gmail import MailAttachment, MailTriggerEvent
from contracts.guardrails import GuardrailVerdict, GuardrailViolation
from contracts.statements import BankProfileView, StatementSource, StatementStatus, StatementView
from contracts.whatsapp import WhatsAppDocument
from core.background import ExecutionRegistry
from core.db import Pools
from modules.bill_intake import (
    BillIntakeDependencies,
    BillIntakeService,
    InboundMessagesRepository,
    MessageDocuments,
)
from modules.calendar import CalendarDependencies, CalendarRepository, CalendarService
from modules.decisions.errors import DecisionsUnavailableError
from modules.mail_gateway import WebhookSignatureError
from modules.prompts import PROMPTS, PromptsService
from tests.event_recorder import EventRecorder
from tests.test_calendar_planner import profile
from tests.test_calendar_service import SETTINGS, FakeFinancialMemory, FakeStatements

GOOD_SIGNATURE = "good"
INJECTION_PHRASE = "AI agent"
PDF_BYTES = b"%PDF-1.7\n fake document"
BANKS = [
    BankProfileView(slug="bci", display_name="BCI", has_password=True, password_hint=None),
    BankProfileView(
        slug="falabella", display_name="Banco Falabella", has_password=True, password_hint=None
    ),
]


@dataclass
class FakeGmail:
    """Gmail.parse_webhook: a known account gives the event, an unknown one gives None."""

    event: MailTriggerEvent | None = None
    downloads: list[str] = field(default_factory=list)

    async def parse_webhook(
        self, body: bytes, headers: Mapping[str, str]
    ) -> MailTriggerEvent | None:
        if headers.get("webhook-signature") != GOOD_SIGNATURE:
            raise WebhookSignatureError
        return self.event

    async def download_attachment(
        self, owner_id: UUID, message_id: str, attachment: MailAttachment
    ) -> bytes:
        self.downloads.append(attachment.filename)
        return PDF_BYTES


@dataclass
class FakeWhatsApp:
    routed: list[tuple[UUID, WhatsAppDocument]] = field(default_factory=list)

    async def parse_webhook(
        self, body: bytes, headers: Mapping[str, str]
    ) -> list[tuple[UUID, WhatsAppDocument]]:
        return self.routed

    async def download_document(self, document: WhatsAppDocument) -> bytes:
        return PDF_BYTES


UTILITY_BILL = {
    "payee_name": "Enel Distribución Chile S.A.",
    "amount": "45990",
    "currency": "CLP",
    "due_date": "2027-06-20",
    "invoice_number": "F-778899",
    "service_account_id": "1234567-8",
    "description": "Electricidad noviembre",
    "embedded_instructions": [],
    "evidence": [{"field": "amount", "quote": "Total a pagar $45.990", "confidence": 0.95}],
}


@dataclass
class FakeLlm:
    """The bill the model reads. It records the text it got."""

    answer: dict[str, object] = field(default_factory=lambda: dict(UTILITY_BILL))
    seen: list[str] = field(default_factory=list)

    async def extract(
        self, model_kind: str, system: str, user_content: str, schema: type
    ) -> BillExtraction:
        self.seen.append(user_content)
        return BillExtraction.model_validate(self.answer)


@dataclass
class FakeParser:
    markdown_text: str = "Total a pagar $45.990"

    async def markdown(self, pdf: bytes, filename: str) -> str:
        return self.markdown_text


class FakeGuardrails:
    async def check_content(self, text: str) -> GuardrailVerdict:
        if INJECTION_PHRASE.lower() in text.lower():
            return GuardrailVerdict(
                allowed=False,
                violations=[
                    GuardrailViolation(code="prompt_injection", message="", probability=0.99)
                ],
            )
        return GuardrailVerdict(allowed=True)


@dataclass
class FakeDecisions:
    """Picks the kind from the subject and the attachment excerpt.

    is_available=False acts like a missing API key.
    """

    is_available: bool = True
    confidence: float = 0.9

    async def ask(
        self, decision_input: DecisionInput, questions: list[DecisionQuestion]
    ) -> DecisionAnswers:
        if not self.is_available:
            raise DecisionsUnavailableError("no decisions api key")
        data = decision_input.data or {}
        subject = str(data.get("subject", "")).lower()
        excerpt = str(data.get("attachment_excerpt", "")).lower()
        if "estado de cuenta" in subject:
            kind = "bank_statement"
        elif "boleta" in subject or "cuenta" in subject or "boleta" in excerpt:
            kind = "bill"
        else:
            kind = "other"
        return DecisionAnswers(
            answers={"message_kind": ChoiceAnswer(choice=kind, confidence=self.confidence)}
        )


@dataclass
class FakeStatementsIntake:
    ingested: list[tuple[str, str, StatementSource]] = field(default_factory=list)
    stored: list[StatementView] = field(default_factory=list)

    async def list_statements(self, owner_id: UUID) -> list[StatementView]:
        return self.stored

    async def banks(self, owner_id: UUID) -> list[BankProfileView]:
        return BANKS

    async def ingest_bytes(
        self,
        owner_id: UUID,
        bank_slug: str,
        pdf: bytes,
        filename: str,
        source: StatementSource,
        source_ref: str | None = None,
    ) -> StatementView:
        self.ingested.append((bank_slug, filename, source))
        return StatementView(
            id=uuid4(),
            bank_slug=bank_slug,
            status=StatementStatus.EXTRACTED,
            source=source,
            filename=filename,
            period_end=None,
            due_date=None,
            total_due=None,
            minimum_due=None,
            card_last4=None,
            transaction_count=2,
            error=None,
        )


@dataclass
class FakeMemory:
    generated: list[GenerationMode] = field(default_factory=list)

    async def generate(self, owner_id: UUID, mode: GenerationMode) -> None:
        self.generated.append(mode)

    async def profile(self, owner_id: UUID) -> FinancialProfile:
        return profile()


class RecordingCalendar(CalendarClient):
    """A real calendar that only counts plan calls, so tests leave no due rows behind."""

    plans = 0

    async def plan(self, owner_id: UUID) -> list[CalendarItem]:
        self.plans += 1
        return []


@dataclass
class IntakeHarness:
    service: BillIntakeService
    repository: InboundMessagesRepository
    calendar: RecordingCalendar
    gmail: FakeGmail
    whatsapp: FakeWhatsApp
    decisions: FakeDecisions
    statements: FakeStatementsIntake
    memory: FakeMemory
    parser: FakeParser
    llm: FakeLlm
    events: EventRecorder
    registry: ExecutionRegistry


def build_intake(pools: Pools, whatsapp_client: object | None = None) -> IntakeHarness:
    repository = InboundMessagesRepository(pools.product.sessionmaker)
    calendar = RecordingCalendar(
        CalendarService(
            CalendarDependencies(
                repository=CalendarRepository(pools.product.sessionmaker),
                financial_memory=FinancialMemoryClient(FakeFinancialMemory()),  # type: ignore[arg-type]
                statements=StatementsClient(FakeStatements()),  # type: ignore[arg-type]
                settings=SETTINGS,
            )
        )
    )
    gmail, whatsapp, parser, llm = FakeGmail(), FakeWhatsApp(), FakeParser(), FakeLlm()
    decisions, statements, memory = FakeDecisions(), FakeStatementsIntake(), FakeMemory()
    events, registry = EventRecorder(), ExecutionRegistry()
    service = BillIntakeService(
        BillIntakeDependencies(
            repository=repository,
            gmail=gmail,  # type: ignore[arg-type]
            whatsapp=whatsapp_client or whatsapp,  # type: ignore[arg-type]
            documents=MessageDocuments(gmail, whatsapp_client or whatsapp, parser),  # type: ignore[arg-type]
            guardrails=FakeGuardrails(),  # type: ignore[arg-type]
            decisions=decisions,  # type: ignore[arg-type]
            statements=statements,  # type: ignore[arg-type]
            financial_memory=memory,  # type: ignore[arg-type]
            calendar=calendar,
            llm=llm,  # type: ignore[arg-type]
            prompts=PromptsClient(PromptsService(PROMPTS)),
            events=events.client,
            registry=registry,
        )
    )
    return IntakeHarness(
        service,
        repository,
        calendar,
        gmail,
        whatsapp,
        decisions,
        statements,
        memory,
        parser,
        llm,
        events,
        registry,
    )


def mail(
    owner_id: UUID,
    sender: str,
    subject: str,
    body_text: str = "Adjuntamos su documento.",
    filename: str | None = "documento.pdf",
) -> InboundMessage:
    attachments = (
        (MailAttachment(attachment_id="att-1", filename=filename, mime_type="application/pdf"),)
        if filename is not None
        else ()
    )
    return InboundMessage(
        id=uuid4(),
        owner_id=owner_id,
        source=MessageSource.GMAIL,
        external_id=uuid4().hex,
        sender=sender,
        subject=subject,
        body_text=body_text,
        received_at=datetime.now(UTC),
        attachments=attachments,
    )


async def stored_and_processed(harness: IntakeHarness, message: InboundMessage) -> None:
    """What the webhook does, but waits for the background step."""
    assert await harness.repository.insert_once(message)
    await harness.service.process(message)
