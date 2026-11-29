from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from contracts.gmail import MailAttachment, MailMessage
from core.db import Pools
from modules.onboarding import bank_catalog
from modules.statements import discovery
from modules.statements.banks import COUNTRY_SUFFIXES, _normalize, resolve, search_names
from tests.fake_statement_pipeline import StatementPipeline, build_pipeline

SINCE = date(2025, 11, 29)


@pytest.mark.parametrize(
    ("today", "months", "expected"),
    [
        (date(2026, 11, 29), 12, date(2025, 11, 29)),
        (date(2026, 3, 31), 1, date(2026, 2, 28)),
        (date(2026, 1, 15), 6, date(2025, 7, 15)),
        (date(2028, 2, 29), 12, date(2027, 2, 28)),
    ],
)
def test_the_window_starts_the_same_day_months_ago(
    today: date, months: int, expected: date
) -> None:
    assert discovery.window_start(today, months) == expected


@pytest.fixture
def pipeline(pools: Pools) -> StatementPipeline:
    return build_pipeline(pools)


def _bci_statement(message_id: str, *, with_details: bool = True) -> MailMessage:
    """The way BCI really sends it: a third-party mailer and a generic file name."""
    return MailMessage(
        message_id=message_id,
        thread_id=None,
        sender="BCI <bci@eeccvirtual.cl>",
        subject="Estado de Cuenta Tarjeta de Credito Bci",
        body_text=(
            "Adjunto encontrarás el Estado de Cuenta de tu Tarjeta de Crédito Bci. Para abrirlo "
            "debes ingresar tu clave que corresponde a tu RUT sin dígito verificador."
            if with_details
            else ""
        ),
        received_at=datetime(2026, 11, 5, tzinfo=UTC),
        attachments=(
            (
                MailAttachment(
                    attachment_id=f"att-{message_id}",
                    filename="EECCvirtual.pdf",
                    mime_type="application/octet-stream",
                ),
            )
            if with_details
            else ()
        ),
    )


def test_bci_is_searched_by_its_mailer_and_by_name() -> None:
    queries = discovery.gmail_queries(resolve("BCI"), SINCE)

    assert queries[0].startswith("from:(eeccvirtual.cl OR bci.cl OR mail.bci.cl) ")
    assert queries[1].startswith('(bci OR "banco de credito e inversiones") (')
    assert all("has:attachment filename:pdf after:2025/11/29" in query for query in queries)


def test_falabella_is_searched_on_both_its_bank_and_cmr_card_senders() -> None:
    [by_sender, by_name] = discovery.gmail_queries(resolve("Banco Falabella"), SINCE)

    assert "bancofalabella.cl" in by_sender and "cmr.cl" in by_sender
    assert by_name.startswith("(falabella OR cmr) (")
    assert "cartolas" in by_name


def test_a_bank_outside_the_catalog_is_searched_by_name_without_its_country() -> None:
    [query] = discovery.gmail_queries(resolve("Santander México"), SINCE)

    assert "from:" not in query
    assert query.startswith("(santander) ")
    assert '"estado de cuenta"' in query and "statement" in query and "fatura" in query


@pytest.mark.parametrize(
    ("bank_name", "expected"),
    [
        ("Banco de Chile", ("banco de chile",)),
        ("Banco Falabella", ("falabella", "cmr")),
        ("Itaú", ("itau", "itaú")),
        ("TD Canada Trust", ("td canada trust",)),
        ("Scotiabank Perú", ("scotiabank",)),
        ("Banco Nación Argentina", ("nacion", "nación")),
    ],
)
def test_search_names(bank_name: str, expected: tuple[str, ...]) -> None:
    assert search_names(resolve(bank_name)) == expected


def test_every_catalog_country_is_a_known_suffix() -> None:
    countries = {_normalize(country.name) for country in bank_catalog.BANK_COUNTRIES}

    assert countries <= set(COUNTRY_SUFFIXES)


async def test_discover_finds_bci_statements_from_its_mailer(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    pipeline.gmail.messages = [_bci_statement("nov"), _bci_statement("oct")]

    emails = await pipeline.service.discover(owner_id, "bci", 6)

    assert {email.message_id for email in emails} == {"nov", "oct"}
    assert all(email.attachment.filename == "EECCvirtual.pdf" for email in emails)


async def test_discover_reads_the_full_message_when_the_search_left_out_the_pdf(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    pipeline.gmail.messages = [_bci_statement("nov", with_details=False)]
    pipeline.gmail.full_messages = {"nov": _bci_statement("nov")}

    [email] = await pipeline.service.discover(owner_id, "bci", 6)

    assert pipeline.gmail.fetched == ["nov"]
    assert email.attachment.filename == "EECCvirtual.pdf"
    assert email.hint is not None


async def test_discover_merges_the_same_email_found_by_two_searches(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    since = discovery.window_start(datetime.now(UTC).date(), 6)
    sender_query, name_query = discovery.gmail_queries(resolve("BCI"), since)
    pipeline.gmail.results_by_query = {
        sender_query: [_bci_statement("nov")],
        name_query: [_bci_statement("nov"), _bci_statement("oct")],
    }

    emails = await pipeline.service.discover(owner_id, "bci", 6)

    assert sorted(email.message_id for email in emails) == ["nov", "oct"]


def _message(subject: str, filename: str) -> MailMessage:
    return MailMessage(
        message_id="m",
        thread_id=None,
        sender="",
        subject=subject,
        body_text="",
        received_at=datetime(2026, 11, 5, tzinfo=UTC),
        attachments=(MailAttachment(attachment_id="a", filename=filename, mime_type=None),),
    )


@pytest.mark.parametrize(
    ("subject", "filename", "is_statement"),
    [
        ("Bryan Javier, adjuntamos tus Cartolas Banco Falabella", "ECBF_CC_202609.pdf", True),
        (
            "Información CMR Mastercard Elite Vencimiento 30 Noviembre",
            "Estado de Cuenta CMR.pdf",
            True,
        ),
        ("Estado de Cuenta Tarjeta de Credito Bci", "EECCvirtual.pdf", True),
        ("Aprovecha 6 cuotas sin interés", "bases-promocion.pdf", False),
    ],
)
def test_the_fallback_check_reads_the_subject_and_the_pdf_name(
    subject: str, filename: str, is_statement: bool
) -> None:
    assert discovery._names_a_statement(_message(subject, filename)) is is_statement


async def test_discover_keeps_every_statement_of_the_year(pipeline: StatementPipeline) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    pipeline.gmail.messages = [_bci_statement(f"msg-{index}") for index in range(40)]

    emails = await pipeline.service.discover(owner_id, "bci", 12)

    assert len(emails) == 40
