import asyncio
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from api.app import create_app
from api.deps import get_current_user
from api.routers.onboarding import _onboarding_frames
from clients.onboarding import OnboardingClient
from contracts.auth import CurrentUser
from contracts.gmail import GmailConnectionStatus
from contracts.onboarding import OnboardingMessage, OnboardingStep, RetryForm, WhatsAppForm
from core.db import Pools
from modules.onboarding.templates import STOPPED_TEXT
from tests.fake_onboarding import OnboardingRig, build_rig
from tests.fake_statement_pipeline import MAX_PDF_BYTES
from tests.statement_pdfs import blank_pdf

FOLLOW_TIMEOUT_SECONDS = 5


@pytest.fixture
def rig(pools: Pools) -> OnboardingRig:
    return build_rig(pools)


def _app(rig: OnboardingRig, owner_id: UUID) -> FastAPI:
    app = create_app()
    app.state.clients = SimpleNamespace(onboarding=OnboardingClient(rig.service))
    app.state.settings = SimpleNamespace(onboarding=SimpleNamespace(max_pdf_bytes=MAX_PDF_BYTES))
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=owner_id, email="owner@example.com"
    )
    return app


def _client(rig: OnboardingRig, owner_id: UUID) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=_app(rig, owner_id))
    return httpx.AsyncClient(transport=transport, base_url="http://api")


async def _collect_until_form(rig: OnboardingRig, owner_id: UUID) -> list[OnboardingMessage]:
    messages = await rig.service.follow(owner_id, 0, keep_alive_s=1)
    seen: list[OnboardingMessage] = []
    async with asyncio.timeout(FOLLOW_TIMEOUT_SECONDS):
        async for message in messages:
            if message is None:
                continue
            seen.append(message)
            if isinstance(message.form, WhatsAppForm):
                await messages.aclose()  # type: ignore[attr-defined]
                return seen
    return seen


async def test_the_api_answers_a_form_once_and_returns_409_the_second_time(
    rig: OnboardingRig,
) -> None:
    owner_id = uuid4()
    async with _client(rig, owner_id) as http:
        assert (await http.get("/onboarding")).json()["messages"] == []
        started = (await http.post("/onboarding/start")).json()
        assert started["step"] == "connect_gmail"
        form_id = started["messages"][-1]["form_id"]
        body = {"kind": "gmail_connect", "connected": True}
        first = await http.post(f"/onboarding/forms/{form_id}", json=body)
        second = await http.post(f"/onboarding/forms/{form_id}", json=body)
        assert first.status_code == 200 and first.json()["step"] == "banks"
        assert second.status_code == 409


async def test_two_followers_see_the_same_progress_lines(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    async with _client(rig, owner_id) as http:
        started = (await http.post("/onboarding/start")).json()
        await http.post(
            f"/onboarding/forms/{started['messages'][-1]['form_id']}",
            json={"kind": "gmail_connect", "connected": False},
        )
        first_tab = asyncio.create_task(_collect_until_form(rig, owner_id))
        second_tab = asyncio.create_task(_collect_until_form(rig, owner_id))
        await asyncio.sleep(0.05)
        uploaded = await http.post(
            "/onboarding/uploads",
            data={"banks": ["BCI", "BCI"]},
            files=[
                ("files", ("oct.pdf", blank_pdf(), "application/pdf")),
                ("files", ("nov.pdf", blank_pdf() + b"\n%nov", "application/pdf")),
            ],
        )
        assert uploaded.status_code == 200
        first, second = await first_tab, await second_tab

    assert [message.seq for message in first] == [message.seq for message in second]
    progress = [message.text for message in first if message.kind == "progress"]
    assert progress.count("BCI: movimientos leídos") == 2
    read_data = [message.data for message in first if message.text == "BCI: movimientos leídos"]
    assert read_data == [{"event": "status", "bank": "BCI", "status": "extracted"}] * 2
    assert len({message.seq for message in first}) == len(first)


async def test_the_stream_sends_keep_alive_frames_and_message_frames(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    await rig.service.start(owner_id)
    messages = await rig.service.follow(owner_id, 0, keep_alive_s=0.05)
    frames = _onboarding_frames(messages)
    received = [await anext(frames) for _ in range(4)]
    await frames.aclose()
    assert received[0] == ": connected\n\n"
    assert received[1].startswith("event: onboarding_message\ndata: ")
    assert received[3] == ": keep-alive\n\n"


async def test_a_restart_during_analyze_offers_the_retry_form(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    await rig.repository.create_session(owner_id)
    await rig.repository.move(owner_id, OnboardingStep.ANALYZE)

    assert await rig.service.sweep_interrupted() >= 1
    assert await rig.service.sweep_interrupted() == 0

    view = await rig.service.view(owner_id)
    assert view.step is OnboardingStep.ANALYZE
    assert isinstance(view.messages[-1].form, RetryForm)
    assert view.messages[-1].text == STOPPED_TEXT


async def _open_bank_form(http: httpx.AsyncClient) -> str:
    started = (await http.post("/onboarding/start")).json()
    gmail_skipped = await http.post(
        f"/onboarding/forms/{started['messages'][-1]['form_id']}",
        json={"kind": "gmail_connect", "connected": False},
    )
    return gmail_skipped.json()["messages"][-1]["form_id"]


async def _upload(http: httpx.AsyncClient, bank_name: str) -> httpx.Response:
    return await http.post(
        "/onboarding/uploads",
        data={"banks": [bank_name]},
        files=[("files", ("oct.pdf", blank_pdf(), "application/pdf"))],
    )


async def test_a_bank_name_of_only_spaces_is_rejected(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    async with _client(rig, owner_id) as http:
        bank_form_id = await _open_bank_form(http)

        response = await http.post(
            f"/onboarding/forms/{bank_form_id}", json={"kind": "bank_select", "banks": [" "]}
        )

    assert response.status_code == 422
    assert await rig.pipeline.service.banks(owner_id) == []


async def test_an_upload_for_a_blank_bank_is_rejected(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    async with _client(rig, owner_id) as http:
        await _open_bank_form(http)

        response = await _upload(http, "   ")

    assert response.status_code == 422
    assert await rig.pipeline.service.banks(owner_id) == []


async def test_an_upload_must_name_one_of_the_chosen_banks(rig: OnboardingRig) -> None:
    owner_id = uuid4()
    rig.gmail.status_value = GmailConnectionStatus.DISCONNECTED
    async with _client(rig, owner_id) as http:
        bank_form_id = await _open_bank_form(http)
        await http.post(
            f"/onboarding/forms/{bank_form_id}",
            json={"kind": "bank_select", "banks": ["Banco de Chile"]},
        )
        await rig.settled(owner_id)

        unknown_bank = await _upload(http, "no-such-bank")
        chosen_bank = await _upload(http, "banco-de-chile")

    assert unknown_bank.status_code == 422
    assert chosen_bank.status_code == 200
    assert [bank.slug for bank in await rig.pipeline.service.banks(owner_id)] == ["banco-de-chile"]
