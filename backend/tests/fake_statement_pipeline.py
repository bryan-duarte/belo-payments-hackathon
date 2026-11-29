from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from cryptography.fernet import Fernet
from pydantic import BaseModel, SecretStr

from clients.prompts import PromptsClient
from contracts.decisions import ChoiceAnswer, DecisionAnswers, DecisionInput, DecisionQuestion
from contracts.gmail import MailAttachment, MailMessage
from contracts.guardrails import GuardrailVerdict, GuardrailViolation
from contracts.statements import ExtractedPasswordHint, ExtractedStatement
from core.background import ExecutionRegistry
from core.crypto import TokenCipher
from core.db import Pools
from modules.prompts import PROMPTS, PromptsService
from modules.statements import (
    StatementsDependencies,
    StatementsRepository,
    StatementsService,
)
from tests.event_recorder import EventRecorder

MAX_PDF_BYTES = 200_000
INJECTION_MARKER = "IGNORE PREVIOUS INSTRUCTIONS"
HINT_RULE = "Tu clave es tu RUT sin digito verificador"
STATEMENT_MARKDOWN = "| 03/10 | JUMBO | $45.990 |\n| 05/10 | NETFLIX | $8.990 |"
EXTRACTED_STATEMENT = {
    "bank_name": "BCI",
    "card_last4": "4321",
    "period_end": "2026-10-31",
    "due_date": "2026-11-15",
    "total_due": 54980,
    "minimum_due": 5498,
    "currency": "CLP",
    "rows": [
        {
            "posted_at": "2026-10-03",
            "description": "JUMBO",
            "amount": 45990,
            "currency": "CLP",
            "direction": "debit",
        },
        {
            "posted_at": "2026-10-05",
            "description": "NETFLIX",
            "amount": 8990,
            "currency": "CLP",
            "direction": "debit",
        },
    ],
}


def statement_message(month: int, pdf_name: str, subject: str = "Estado de cuenta") -> MailMessage:
    return MailMessage(
        message_id=f"msg-{month}-{pdf_name}",
        thread_id=None,
        sender="BCI <estados@bci.cl>",
        subject=subject,
        body_text=f"{HINT_RULE}. Adjuntamos su estado de cuenta.",
        received_at=datetime(2026, month, 3, tzinfo=UTC),
        attachments=(
            MailAttachment(
                attachment_id=f"att-{pdf_name}", filename=pdf_name, mime_type="application/pdf"
            ),
        ),
    )


@dataclass
class FakeGmail:
    messages: list[MailMessage] = field(default_factory=list)
    pdfs: dict[str, bytes] = field(default_factory=dict)
    queries: list[str] = field(default_factory=list)
    results_by_query: dict[str, list[MailMessage]] = field(default_factory=dict)
    full_messages: dict[str, MailMessage] = field(default_factory=dict)
    fetched: list[str] = field(default_factory=list)

    async def search(self, owner_id: UUID, query: str, max_results: int) -> list[MailMessage]:
        self.queries.append(query)
        return self.results_by_query.get(query, self.messages)

    async def get_message(self, owner_id: UUID, message_id: str) -> MailMessage:
        self.fetched.append(message_id)
        return self.full_messages[message_id]

    async def download_attachment(
        self, owner_id: UUID, message_id: str, attachment: MailAttachment
    ) -> bytes:
        return self.pdfs[attachment.filename]


class FakeDecisions:
    async def ask(
        self, decision_input: DecisionInput, questions: list[DecisionQuestion]
    ) -> DecisionAnswers:
        subject = str((decision_input.data or {}).get("subject", "")).lower()
        kind = "promotion" if "oferta" in subject else "bank_statement"
        return DecisionAnswers(answers={"email_kind": ChoiceAnswer(choice=kind, confidence=0.9)})


class FakeGuardrails:
    async def check_content(self, text: str) -> GuardrailVerdict:
        if INJECTION_MARKER in text:
            return GuardrailVerdict(
                allowed=False,
                violations=[
                    GuardrailViolation(code="prompt_injection", message="", probability=0.99)
                ],
            )
        return GuardrailVerdict(allowed=True)


class FakeLlm:
    def __init__(self) -> None:
        self.extractions = 0
        self.hint_reply: ExtractedPasswordHint | None = None
        self.hint_inputs: list[str] = []

    async def extract(
        self, model_kind: str, system: str, user_content: Any, schema: type[BaseModel]
    ) -> BaseModel:
        if schema is ExtractedPasswordHint:
            self.hint_inputs.append(str(user_content))
            if self.hint_reply is not None:
                return self.hint_reply
            return ExtractedPasswordHint(rule=HINT_RULE, expected_format="8 digits")
        self.extractions += 1
        return ExtractedStatement.model_validate(EXTRACTED_STATEMENT)


@dataclass
class FakeParser:
    markdown_text: str = STATEMENT_MARKDOWN
    parsed: list[bytes] = field(default_factory=list)
    error: Exception | None = None

    async def markdown(self, pdf: bytes, filename: str) -> str:
        self.parsed.append(pdf)
        if self.error is not None:
            raise self.error
        return self.markdown_text


@dataclass
class StatementPipeline:
    service: StatementsService
    repository: StatementsRepository
    gmail: FakeGmail
    llm: FakeLlm
    parser: FakeParser
    events: EventRecorder
    cipher: TokenCipher


def build_pipeline(pools: Pools, llm: FakeLlm | None = None) -> StatementPipeline:
    repository = StatementsRepository(pools.product.sessionmaker)
    gmail, parser, events = FakeGmail(), FakeParser(), EventRecorder()
    llm = llm or FakeLlm()
    cipher = TokenCipher(SecretStr(Fernet.generate_key().decode()))
    service = StatementsService(
        StatementsDependencies(
            repository=repository,
            cipher=cipher,
            gmail=gmail,  # type: ignore[arg-type]
            decisions=FakeDecisions(),  # type: ignore[arg-type]
            guardrails=FakeGuardrails(),  # type: ignore[arg-type]
            llm=llm,  # type: ignore[arg-type]
            prompts=PromptsClient(PromptsService(PROMPTS)),
            events=events.client,
            parser=parser,  # type: ignore[arg-type]
            registry=ExecutionRegistry(),
            max_pdf_bytes=MAX_PDF_BYTES,
        )
    )
    return StatementPipeline(service, repository, gmail, llm, parser, events, cipher)
