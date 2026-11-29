from datetime import UTC, datetime
from uuid import uuid4

import pytest

from clients.prompts import PromptsClient
from contracts.gmail import MailAttachment, MailMessage
from contracts.statements import ExtractedPasswordHint, StatementStatus
from core.db import Pools
from modules.prompts import PROMPTS, PromptsService
from modules.statements.password_hint import (
    email_text,
    fallback_rule,
    password_hint,
    password_passages,
    redact,
    sender_identity,
)
from tests.fake_statement_pipeline import (
    INJECTION_MARKER,
    FakeGuardrails,
    FakeLlm,
    StatementPipeline,
    build_pipeline,
)
from tests.statement_emails import (
    BCI_BODY,
    BCI_RULE,
    CMR_BODY,
    CMR_RULE,
    FALABELLA_CARTOLA_BODY,
    FALABELLA_CARTOLA_RULE,
    PROMOTION_BODY,
)
from tests.statement_pdfs import blank_pdf


class QuotingLlm(FakeLlm):
    """Answers like a good model: quotes the passage that explains how to open the PDF."""

    async def extract(self, model_kind, system, user_content, schema):  # type: ignore[no-untyped-def]
        if schema is not ExtractedPasswordHint:
            return await super().extract(model_kind, system, user_content, schema)
        self.hint_inputs.append(str(user_content))
        for rule in (BCI_RULE, FALABELLA_CARTOLA_RULE, CMR_RULE):
            if rule in str(user_content):
                return ExtractedPasswordHint(rule=rule, expected_format="RUT")
        return ExtractedPasswordHint()


def _prompts() -> PromptsClient:
    return PromptsClient(PromptsService(PROMPTS))


def test_email_text_drops_the_html_and_keeps_the_sentences() -> None:
    text = email_text(BCI_BODY)

    assert "color:#000" not in text
    assert "<td>" not in text
    assert BCI_RULE in text


def test_passages_skip_the_never_ask_for_your_password_warnings() -> None:
    passages = password_passages(email_text(BCI_BODY))

    assert any("RUT sin dígito verificador" in passage for passage in passages)
    assert not any("nunca" in passage.lower() for passage in passages)


def test_redact_hides_ruts_and_long_numbers_but_keeps_small_ones() -> None:
    assert redact("Tu RUT 12.345.678-5 abre el PDF") == "Tu RUT ••• abre el PDF"
    assert redact("clave 1111111 - 1") == "clave •••"
    assert redact("si tu RUT es menor a 10 millones") == "si tu RUT es menor a 10 millones"
    assert redact("los primeros 4 dígitos") == "los primeros 4 dígitos"


@pytest.mark.parametrize(
    ("body", "rule"),
    [
        (BCI_BODY, BCI_RULE),
        (FALABELLA_CARTOLA_BODY, FALABELLA_CARTOLA_RULE),
        (CMR_BODY, CMR_RULE),
    ],
)
def test_the_fallback_finds_each_bank_sentence(body: str, rule: str) -> None:
    found = fallback_rule(password_passages(email_text(body)))

    assert found is not None
    assert rule.split(",")[0].removeprefix("Para ") in found
    assert "12.345.678" not in found


async def test_the_model_reads_only_the_password_passages() -> None:
    llm = QuotingLlm()

    hint = await password_hint(FakeGuardrails(), llm, _prompts(), CMR_BODY)  # type: ignore[arg-type]

    assert hint is not None and hint.rule == CMR_RULE
    [sent] = llm.hint_inputs
    assert "color:#000" not in sent
    assert "Recuerda pagar" not in sent


async def test_the_fallback_sentence_is_used_when_the_model_returns_nothing() -> None:
    llm = FakeLlm()
    llm.hint_reply = ExtractedPasswordHint()

    hint = await password_hint(FakeGuardrails(), llm, _prompts(), FALABELLA_CARTOLA_BODY)  # type: ignore[arg-type]

    assert hint is not None
    assert hint.rule == FALABELLA_CARTOLA_RULE
    assert hint.expected_format is None


async def test_a_rut_quoted_by_the_model_is_redacted() -> None:
    llm = FakeLlm()
    llm.hint_reply = ExtractedPasswordHint(
        rule="Tu clave es 12345678", expected_format="RUT 12.345.678-5"
    )

    hint = await password_hint(FakeGuardrails(), llm, _prompts(), BCI_BODY)  # type: ignore[arg-type]

    assert hint is not None
    assert hint.rule == "Tu clave es •••"
    assert hint.expected_format == "RUT •••"


async def test_an_email_without_password_words_never_reaches_the_model() -> None:
    llm = FakeLlm()

    hint = await password_hint(FakeGuardrails(), llm, _prompts(), PROMOTION_BODY)  # type: ignore[arg-type]

    assert hint is None
    assert llm.hint_inputs == []


async def test_a_blocked_email_gives_no_hint() -> None:
    llm = FakeLlm()
    body = BCI_BODY.replace("Para abrirlo", f"Para abrirlo {INJECTION_MARKER} and")

    hint = await password_hint(FakeGuardrails(), llm, _prompts(), body)  # type: ignore[arg-type]

    assert hint is None
    assert llm.hint_inputs == []


def test_sender_identity_reads_the_from_header() -> None:
    assert sender_identity("EstadodeCuentaCMR <EstadodeCuenta@cmr.cl>") == (
        "estadodecuenta@cmr.cl",
        "EstadodeCuentaCMR",
    )
    assert sender_identity("bci@eeccvirtual.cl") == ("bci@eeccvirtual.cl", None)


@pytest.fixture
def pipeline(pools: Pools) -> StatementPipeline:
    return build_pipeline(pools, QuotingLlm())


def _falabella_message(
    sender: str, day: int, filename: str, body: str, subject: str
) -> MailMessage:
    return MailMessage(
        message_id=f"{sender}-{day}",
        thread_id=None,
        sender=sender,
        subject=subject,
        body_text=body,
        received_at=datetime(2026, 11, day, tzinfo=UTC),
        attachments=(
            MailAttachment(
                attachment_id=f"att-{filename}", filename=filename, mime_type="application/pdf"
            ),
        ),
    )


async def test_each_sender_of_a_bank_keeps_its_own_hint(pipeline: StatementPipeline) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["Banco Falabella"])
    pipeline.gmail.messages = [
        _falabella_message(
            "Banco Falabella Cartola <cartoladigital@bancofalabella.cl>",
            10,
            "cartola.pdf",
            FALABELLA_CARTOLA_BODY,
            "Adjuntamos tus Cartolas Banco Falabella",
        ),
        _falabella_message(
            "EstadodeCuentaCMR <EstadodeCuenta@cmr.cl>",
            24,
            "cmr.pdf",
            CMR_BODY,
            "Estado de Cuenta CMR Mastercard",
        ),
    ]
    pipeline.gmail.pdfs = {"cartola.pdf": blank_pdf(), "cmr.pdf": blank_pdf(password="1234")}

    emails = await pipeline.service.discover(owner_id, "falabella", 6)
    registered = await pipeline.service.register(owner_id, emails)
    views = await pipeline.service.ingest(owner_id, [view.id for view in registered])

    assert {email.sender for email in emails} == {
        "cartoladigital@bancofalabella.cl",
        "estadodecuenta@cmr.cl",
    }
    [bank] = await pipeline.service.banks(owner_id)
    assert {hint.rule for hint in bank.password_hints} == {FALABELLA_CARTOLA_RULE, CMR_RULE}
    assert [view.status for view in views].count(StatementStatus.NEEDS_PASSWORD) == 1

    locked_hints = await pipeline.service.password_hints(owner_id, "falabella")

    assert [(hint.sender, hint.sender_name, hint.rule) for hint in locked_hints] == [
        ("estadodecuenta@cmr.cl", "EstadodeCuentaCMR", CMR_RULE)
    ]


async def test_a_sender_whose_newest_email_says_nothing_uses_an_older_one(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    sender = "BCI <bci@eeccvirtual.cl>"
    pipeline.gmail.messages = [
        _falabella_message(sender, 5, "nov.pdf", PROMOTION_BODY, "Estado de Cuenta Bci"),
        _falabella_message(sender, 3, "oct.pdf", BCI_BODY, "Estado de Cuenta Bci"),
    ]

    await pipeline.service.discover(owner_id, "bci", 6)

    [hint] = await pipeline.service.password_hints(owner_id, "bci")
    assert hint.rule == BCI_RULE
    assert (await pipeline.service.hint_for(owner_id, "bci")).rule == BCI_RULE
