import asyncio
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr

from contracts.events import DomainEventType
from contracts.financial_memory import GenerationMode
from contracts.gmail import GmailConnectionStatus
from contracts.onboarding import (
    BankSelectAnswer,
    BankSelectForm,
    GmailConnectAnswer,
    GmailConnectForm,
    OnboardingStatus,
    OnboardingStep,
    PasswordAnswer,
    PasswordForm,
    RetryForm,
    UploadForm,
    WhatsAppAnswer,
    WhatsAppForm,
)
from contracts.statements import StatementUpload
from core.db import Pools
from modules.onboarding import FormNotOpenError, OnboardingStepError
from modules.onboarding.templates import STOPPED_TEXT
from tests.fake_onboarding import OnboardingRig, build_rig
from tests.fake_statement_pipeline import HINT_RULE, statement_message
from tests.statement_pdfs import blank_pdf

PASSWORD = "12345678"
WRONG_PASSWORD = "00000000"
FALABELLA = "Banco Falabella"


@pytest.fixture
def rig(pools: Pools) -> OnboardingRig:
    return build_rig(pools)


async def _open_form_id(rig: OnboardingRig, owner_id: UUID) -> UUID:
    form = await rig.settled(owner_id)
    assert form.form_id is not None
    return form.form_id


async def test_start_posts_the_welcome_text_and_the_gmail_form_once(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    view = await rig.service.start(owner_id)
    again = await rig.service.start(owner_id)
    assert view.step is OnboardingStep.CONNECT_GMAIL
    assert [(message.kind, message.role) for message in again.messages] == [
        ("text", "agent"),
        ("form", "agent"),
    ]
    assert view.messages[0].text and "Gmail" in view.messages[0].text
    assert isinstance(view.messages[1].form, GmailConnectForm)


async def test_a_second_answer_to_the_same_form_is_refused(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    await rig.service.start(owner_id)
    form_id = await _open_form_id(rig, owner_id)
    answer = GmailConnectAnswer(kind="gmail_connect", connected=True)
    await rig.service.answer(owner_id, form_id, answer)
    with pytest.raises(FormNotOpenError):
        await rig.service.answer(owner_id, form_id, answer)


async def test_an_answer_of_the_wrong_kind_keeps_the_form_open(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    await rig.service.start(owner_id)
    form_id = await _open_form_id(rig, owner_id)
    with pytest.raises(OnboardingStepError):
        await rig.service.answer(
            owner_id, form_id, BankSelectAnswer(kind="bank_select", banks=["BCI"])
        )
    rig.gmail.status_value = GmailConnectionStatus.INITIATED
    with pytest.raises(OnboardingStepError):
        await rig.service.answer(
            owner_id, form_id, GmailConnectAnswer(kind="gmail_connect", connected=True)
        )
    assert (await rig.settled(owner_id)).form_id == form_id


async def test_locked_statements_ask_for_the_password_until_it_opens_them(
    rig: OnboardingRig,
) -> None:
    owner_id = uuid4()
    rig.pipeline.gmail.messages = [statement_message(10, "oct.pdf")]
    rig.pipeline.gmail.pdfs = {"oct.pdf": blank_pdf(password=PASSWORD)}
    await rig.service.start(owner_id)
    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        GmailConnectAnswer(kind="gmail_connect", connected=True),
    )
    bank_form = await rig.settled(owner_id)
    assert isinstance(bank_form.form, BankSelectForm) and "BCI" in bank_form.form.options
    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        BankSelectAnswer(kind="bank_select", banks=["BCI"]),
    )

    password_form = await rig.settled(owner_id)
    assert isinstance(password_form.form, PasswordForm)
    assert password_form.form.bank_slug == "bci" and password_form.form.hint == HINT_RULE
    assert [(hint.sender, hint.sender_name, hint.rule) for hint in password_form.form.hints] == [
        ("estados@bci.cl", "BCI", HINT_RULE)
    ]
    assert password_form.form_id is not None
    await rig.service.answer(
        owner_id,
        password_form.form_id,
        PasswordAnswer(kind="password", password=SecretStr(WRONG_PASSWORD)),
    )
    reopened = await rig.settled(owner_id)
    assert isinstance(reopened.form, PasswordForm) and reopened.form_id != password_form.form_id
    assert reopened.form_id is not None
    await rig.service.answer(
        owner_id, reopened.form_id, PasswordAnswer(kind="password", password=SecretStr(PASSWORD))
    )

    whatsapp_form = await rig.settled(owner_id)
    assert isinstance(whatsapp_form.form, WhatsAppForm)
    assert rig.memory.generated == [GenerationMode.BACKFILL]
    view = await rig.service.view(owner_id)
    texts = [message.text or "" for message in view.messages]
    assert "Clave enviada para BCI" in texts
    assert not any(PASSWORD in text or WRONG_PASSWORD in text for text in texts)
    assert any("no abrió" in text for text in texts)
    assert [message.kind for message in view.messages].count("summary") == 2

    assert whatsapp_form.form_id is not None
    done = await rig.service.answer(
        owner_id, whatsapp_form.form_id, WhatsAppAnswer(kind="whatsapp_phone", phone="+56912345678")
    )
    assert done.status is OnboardingStatus.COMPLETED and done.step is OnboardingStep.DONE
    assert rig.whatsapp.phones[owner_id] == "+56912345678"
    assert done.messages[-1].kind == "summary"
    assert done.messages[-1].data == {"links": [{"label": "Calendario", "href": "/calendar"}]}
    assert DomainEventType.ONBOARDING_COMPLETED in rig.events.types()


async def test_without_gmail_the_user_uploads_the_pdfs(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    await rig.service.start(owner_id)
    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        GmailConnectAnswer(kind="gmail_connect", connected=False),
    )
    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        BankSelectAnswer(kind="bank_select", banks=["Banco Falabella"]),
    )
    upload_form = await rig.settled(owner_id)
    assert isinstance(upload_form.form, UploadForm)
    assert upload_form.form.bank_options == ["Banco Falabella"]

    await rig.service.upload(
        owner_id,
        [
            StatementUpload(bank_name=FALABELLA, filename="nov.pdf", content=blank_pdf()),
            StatementUpload(bank_name=FALABELLA, filename="notes.txt", content=b"not a pdf"),
        ],
    )

    assert isinstance((await rig.settled(owner_id)).form, WhatsAppForm)
    texts = [message.text or "" for message in (await rig.service.view(owner_id)).messages]
    assert "Subí 2 PDF de Banco Falabella" in texts
    assert "notes.txt: no pude leer este archivo" in texts


async def test_a_failed_step_offers_a_retry_that_resumes_it(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    rig.memory.failures_left = 1
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    await rig.service.start(owner_id)
    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        GmailConnectAnswer(kind="gmail_connect", connected=False),
    )
    await rig.service.upload(
        owner_id, [StatementUpload(bank_name="BCI", filename="nov.pdf", content=blank_pdf())]
    )

    retry_form = await rig.settled(owner_id)
    assert isinstance(retry_form.form, RetryForm) and retry_form.text == STOPPED_TEXT
    assert (await rig.service.view(owner_id)).step is OnboardingStep.ANALYZE

    await rig.service.retry(owner_id)
    assert isinstance((await rig.settled(owner_id)).form, WhatsAppForm)
    with pytest.raises(FormNotOpenError):
        await rig.service.retry(owner_id)


async def test_without_a_whatsapp_number_the_plan_finishes_the_session(pools: Pools) -> None:
    rig = build_rig(pools, sandbox_number="")
    owner_id = uuid4()
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    await rig.service.start(owner_id)
    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        GmailConnectAnswer(kind="gmail_connect", connected=False),
    )
    await rig.service.upload(
        owner_id, [StatementUpload(bank_name="BCI", filename="nov.pdf", content=blank_pdf())]
    )
    for _ in range(250):
        view = await rig.service.view(owner_id)
        if view.status is OnboardingStatus.COMPLETED:
            break
        await asyncio.sleep(0.02)
    assert view.status is OnboardingStatus.COMPLETED


async def test_a_demo_account_gets_the_persona_banks_whatever_it_picks(pools: Pools) -> None:
    rig = build_rig(pools, is_demo=True)
    owner_id = uuid4()
    await rig.service.start(owner_id)
    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        GmailConnectAnswer(kind="gmail_connect", connected=True),
    )

    await rig.service.answer(
        owner_id,
        await _open_form_id(rig, owner_id),
        BankSelectAnswer(kind="bank_select", banks=["Santander"]),
    )

    banks = await rig.pipeline.service.banks(owner_id)
    assert {bank.slug for bank in banks} == {"falabella", "bci"}
