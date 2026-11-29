import asyncio
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from api.app import create_app
from api.deps import get_current_user
from clients.onboarding import OnboardingClient
from clients.statements import StatementsClient
from contracts.auth import CurrentUser
from contracts.financial_memory import GenerationMode
from contracts.gmail import GmailConnectionStatus
from contracts.onboarding import (
    BankSelectAnswer,
    GmailConnectAnswer,
    PasswordAnswer,
    PasswordForm,
    UploadForm,
    WhatsAppForm,
)
from contracts.statements import (
    MAX_UPLOAD_BANKS,
    MAX_UPLOAD_FILES,
    WORKING_STATUSES,
    StatementSource,
    StatementStatus,
    StatementUpload,
    StatementView,
)
from core.db import Pools
from modules.statements import UploadBankLimitError, UploadFileLimitError
from tests.fake_onboarding import OnboardingRig, build_rig
from tests.fake_statement_pipeline import MAX_PDF_BYTES
from tests.statement_pdfs import blank_pdf

PASSWORD = "12345"
WRONG_PASSWORD = "54321"
POLL_ATTEMPTS = 200
POLL_INTERVAL_SECONDS = 0.02
FIVE_BANKS = ["BCI", "Banco Falabella", "Santander México", "Banco de Chile", "Itaú"]


@pytest.fixture
def rig(pools: Pools) -> OnboardingRig:
    return build_rig(pools)


def _client(rig: OnboardingRig, owner_id: UUID) -> httpx.AsyncClient:
    app: FastAPI = create_app()
    app.state.clients = SimpleNamespace(
        onboarding=OnboardingClient(rig.service),
        statements=StatementsClient(rig.pipeline.service),
    )
    app.state.settings = SimpleNamespace(onboarding=SimpleNamespace(max_pdf_bytes=MAX_PDF_BYTES))
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=owner_id, email="owner@example.com"
    )
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://api")


def _upload(bank_name: str, filename: str, password: str | None = None) -> StatementUpload:
    unique_tail = f"\n%{filename}".encode()
    return StatementUpload(
        bank_name=bank_name, filename=filename, content=blank_pdf(password=password) + unique_tail
    )


async def _open_upload_form(rig: OnboardingRig, owner_id: UUID, chosen: list[str]) -> None:
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    await rig.service.start(owner_id)
    gmail_form = await rig.settled(owner_id)
    assert gmail_form.form_id is not None
    await rig.service.answer(
        owner_id, gmail_form.form_id, GmailConnectAnswer(kind="gmail_connect", connected=False)
    )
    bank_form = await rig.settled(owner_id)
    assert bank_form.form_id is not None
    await rig.service.answer(
        owner_id, bank_form.form_id, BankSelectAnswer(kind="bank_select", banks=chosen)
    )
    upload_form = await rig.settled(owner_id)
    assert isinstance(upload_form.form, UploadForm)
    assert upload_form.form.countries and upload_form.form.max_files == MAX_UPLOAD_FILES


async def _settled_statements(rig: OnboardingRig, owner_id: UUID) -> list[StatementView]:
    for _attempt in range(POLL_ATTEMPTS):
        views = await rig.pipeline.service.list_statements(owner_id)
        if not any(view.status in WORKING_STATUSES for view in views):
            return views
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    raise AssertionError("statements did not settle")


async def test_one_onboarding_request_uploads_pdfs_for_three_banks(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    await _open_upload_form(rig, owner_id, ["BCI"])
    async with _client(rig, owner_id) as http:
        response = await http.post(
            "/onboarding/uploads",
            data={"banks": ["BCI", "Santander México", "BCI", "Banco Falabella"]},
            files=[
                ("files", (name, blank_pdf() + suffix, "application/pdf"))
                for name, suffix in (
                    ("bci-oct.pdf", b""),
                    ("santander.pdf", b"\n%mx"),
                    ("bci-nov.pdf", b"\n%nov"),
                    ("falabella.pdf", b"\n%fal"),
                )
            ],
        )

    assert response.status_code == 200
    assert isinstance((await rig.settled(owner_id)).form, WhatsAppForm)
    texts = [message.text or "" for message in (await rig.service.view(owner_id)).messages]
    assert "Subí 2 PDF de BCI, 1 PDF de Santander México y 1 PDF de Banco Falabella" in texts
    statements = await rig.pipeline.service.list_statements(owner_id)
    assert sorted(view.bank_slug for view in statements) == [
        "bci",
        "bci",
        "falabella",
        "santander-mexico",
    ]
    assert rig.memory.generated == [GenerationMode.BACKFILL]


async def test_more_than_24_files_are_refused_before_anything_is_stored(
    rig: OnboardingRig,
) -> None:
    owner_id = uuid4()
    await _open_upload_form(rig, owner_id, ["BCI"])
    too_many = MAX_UPLOAD_FILES + 1
    async with _client(rig, owner_id) as http:
        response = await http.post(
            "/onboarding/uploads",
            data={"banks": ["BCI"] * too_many},
            files=[
                ("files", (f"{index}.pdf", blank_pdf(), "application/pdf"))
                for index in range(too_many)
            ],
        )
    assert response.status_code == 422
    with pytest.raises(UploadFileLimitError):
        await rig.service.upload(
            owner_id, [_upload("BCI", f"{index}.pdf") for index in range(too_many)]
        )
    assert await rig.pipeline.service.list_statements(owner_id) == []


async def test_a_file_without_its_bank_is_refused(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    await _open_upload_form(rig, owner_id, ["BCI"])
    async with _client(rig, owner_id) as http:
        response = await http.post(
            "/statements/uploads",
            data={"banks": ["BCI"]},
            files=[
                ("files", ("a.pdf", blank_pdf(), "application/pdf")),
                ("files", ("b.pdf", blank_pdf(), "application/pdf")),
            ],
        )
    assert response.status_code == 422


async def test_a_sixth_distinct_uploaded_bank_is_refused_with_a_spanish_error(
    rig: OnboardingRig,
) -> None:
    owner_id = uuid4()
    receipt = await rig.service.statement_uploads.upload(
        owner_id,
        [_upload(bank, f"{index}.pdf") for index, bank in enumerate(FIVE_BANKS)],
    )
    assert len(receipt.statements) == MAX_UPLOAD_BANKS
    await _settled_statements(rig, owner_id)

    async with _client(rig, owner_id) as http:
        refused = await http.post(
            "/statements/uploads",
            data={"banks": ["Scotiabank"]},
            files=[("files", ("scotia.pdf", blank_pdf(), "application/pdf"))],
        )
        known_bank = await http.post(
            "/statements/uploads",
            data={"banks": ["Itaú"]},
            files=[("files", ("itau-2.pdf", blank_pdf() + b"\n%2", "application/pdf"))],
        )

    assert refused.status_code == 422
    assert "hasta 5 bancos distintos" in refused.json()["detail"]
    assert known_bank.status_code == 202
    with pytest.raises(UploadBankLimitError):
        await rig.service.statement_uploads.upload(owner_id, [_upload("Scotiabank", "s.pdf")])
    await _settled_statements(rig, owner_id)


async def test_each_locked_bank_gets_its_own_password_form_in_turn(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    await _open_upload_form(rig, owner_id, ["BCI", "Banco Falabella"])
    await rig.service.upload(
        owner_id,
        [
            _upload("BCI", "bci.pdf", password=PASSWORD),
            _upload("Banco Falabella", "falabella.pdf", password=PASSWORD),
        ],
    )

    asked_banks = []
    for _bank in range(2):
        password_form = await rig.settled(owner_id)
        assert isinstance(password_form.form, PasswordForm) and password_form.form_id is not None
        asked_banks.append(password_form.form.bank_slug)
        await rig.service.answer(
            owner_id,
            password_form.form_id,
            PasswordAnswer(kind="password", password=SecretStr(PASSWORD)),
        )

    assert sorted(asked_banks) == ["bci", "falabella"]
    assert isinstance((await rig.settled(owner_id)).form, WhatsAppForm)
    statements = await rig.pipeline.service.list_statements(owner_id)
    assert {view.status for view in statements} == {StatementStatus.EXTRACTED}


async def test_cartolas_upload_asks_the_bank_password_then_backfills_memories(
    rig: OnboardingRig,
) -> None:
    owner_id = uuid4()
    async with _client(rig, owner_id) as http:
        uploaded = await http.post(
            "/statements/uploads",
            data={"banks": ["BCI", "Banco Falabella", "Banco Falabella"]},
            files=[
                ("files", ("bci.pdf", blank_pdf(password=PASSWORD), "application/pdf")),
                ("files", ("falabella.pdf", blank_pdf(), "application/pdf")),
                ("files", ("notes.txt", b"not a pdf", "text/plain")),
            ],
        )
        assert uploaded.status_code == 202
        assert uploaded.json()["rejected"] == ["notes.txt"]
        statements = await _settled_statements(rig, owner_id)
        by_bank = {view.bank_slug: view.status for view in statements}
        assert by_bank == {
            "bci": StatementStatus.NEEDS_PASSWORD,
            "falabella": StatementStatus.EXTRACTED,
        }

        wrong = await http.post("/banks/bci/password", json={"password": WRONG_PASSWORD})
        right = await http.post("/banks/bci/password", json={"password": PASSWORD})

    assert wrong.status_code == 422
    assert right.status_code == 202 and len(right.json()) == 1
    statements = await _settled_statements(rig, owner_id)
    assert {view.status for view in statements} == {StatementStatus.EXTRACTED}
    for _attempt in range(POLL_ATTEMPTS):
        if len(rig.memory.generated) == 2:
            break
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    assert rig.memory.generated == [GenerationMode.BACKFILL, GenerationMode.BACKFILL]


async def test_a_bank_keeps_every_password_that_opened_one_of_its_pdfs(
    rig: OnboardingRig,
) -> None:
    owner_id = uuid4()
    account_password, card_password = "12345678-9", "12345678"
    uploads = rig.service.statement_uploads
    await uploads.upload(
        owner_id,
        [
            _upload("Banco Falabella", "cartola-cuenta.pdf", password=account_password),
            _upload("Banco Falabella", "estado-cmr.pdf", password=card_password),
        ],
    )
    await _settled_statements(rig, owner_id)

    await uploads.unlock(owner_id, "falabella", SecretStr(card_password))
    statuses = {view.filename: view.status for view in await _settled_statements(rig, owner_id)}
    assert statuses == {
        "cartola-cuenta.pdf": StatementStatus.NEEDS_PASSWORD,
        "estado-cmr.pdf": StatementStatus.EXTRACTED,
    }

    await uploads.unlock(owner_id, "falabella", SecretStr(account_password))
    await uploads.unlock(owner_id, "falabella", SecretStr(account_password))
    await uploads.upload(
        owner_id,
        [
            _upload("Banco Falabella", "cartola-cuenta-dic.pdf", password=account_password),
            _upload("Banco Falabella", "estado-cmr-dic.pdf", password=card_password),
        ],
    )
    statements = await _settled_statements(rig, owner_id)
    assert {view.status for view in statements} == {StatementStatus.EXTRACTED}
    [bank] = await rig.pipeline.service.banks(owner_id)
    assert bank.has_password

    await rig.pipeline.service.delete_password(owner_id, "falabella")
    await uploads.upload(
        owner_id, [_upload("Banco Falabella", "estado-cmr-ene.pdf", password=card_password)]
    )
    statuses = {view.filename: view.status for view in await _settled_statements(rig, owner_id)}
    assert statuses["estado-cmr-ene.pdf"] is StatementStatus.NEEDS_PASSWORD


async def test_gmail_statements_are_not_limited_by_the_upload_caps(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    statements = rig.pipeline.service
    gmail_banks = [*FIVE_BANKS, "Scotiabank"]
    await statements.ensure_banks(owner_id, gmail_banks)
    gmail_count = MAX_UPLOAD_FILES + 2
    for index in range(gmail_count):
        bank_slug = statements.bank_slug(gmail_banks[index % len(gmail_banks)])
        await statements.ingest_bytes(
            owner_id,
            bank_slug,
            blank_pdf() + f"\n%gmail-{index}".encode(),
            f"gmail-{index}.pdf",
            StatementSource.GMAIL,
        )

    assert len(await statements.list_statements(owner_id)) == gmail_count
    await statements.check_upload_limits(owner_id, FIVE_BANKS, MAX_UPLOAD_FILES)
