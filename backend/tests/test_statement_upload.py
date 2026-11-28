import asyncio
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from api.deps import get_current_user
from api.routers.statements import statements_router
from clients.statements import StatementsClient
from contracts.auth import CurrentUser
from contracts.statements import WORKING_STATUSES, StatementSource, StatementStatus, StatementView
from core.db import Pools
from modules.statements import (
    StatementNotRetryableError,
    StatementParseError,
    StatementTooLargeError,
)
from tests.fake_statement_pipeline import MAX_PDF_BYTES, StatementPipeline, build_pipeline
from tests.statement_pdfs import blank_pdf

PASSWORD = "12345678"
POLL_ATTEMPTS = 100
POLL_INTERVAL_SECONDS = 0.05


@pytest.fixture
def pipeline(pools: Pools) -> StatementPipeline:
    return build_pipeline(pools)


async def _settled(pipeline: StatementPipeline, owner_id: UUID) -> list[StatementView]:
    for _attempt in range(POLL_ATTEMPTS):
        views = await pipeline.service.list_statements(owner_id)
        if not any(view.status in WORKING_STATUSES for view in views):
            return views
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    raise AssertionError("statements did not settle")


def _app(pipeline: StatementPipeline, owner_id: UUID) -> FastAPI:
    app = FastAPI()
    app.include_router(statements_router)
    app.state.clients = SimpleNamespace(statements=StatementsClient(pipeline.service))
    app.state.settings = SimpleNamespace(onboarding=SimpleNamespace(max_pdf_bytes=MAX_PDF_BYTES))
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=owner_id, email="owner@example.com"
    )
    return app


async def test_an_uploaded_pdf_reaches_needs_password_then_retry_extracts_it(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    transport = httpx.ASGITransport(app=_app(pipeline, owner_id))

    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        uploaded = await http.post(
            "/statements/upload",
            data={"bank_slug": "bci"},
            files={"file": ("oct.pdf", blank_pdf(password=PASSWORD), "application/pdf")},
        )
        assert uploaded.status_code == 202
        assert uploaded.json()["status"] == StatementStatus.DOWNLOADED
        [waiting] = await _settled(pipeline, owner_id)
        assert waiting.status == StatementStatus.NEEDS_PASSWORD
        assert waiting.source == StatementSource.UPLOAD

        await pipeline.repository.set_password(owner_id, "bci", pipeline.cipher.encrypt(PASSWORD))
        retried = await http.post(f"/statements/{waiting.id}/retry")
        assert retried.status_code == 202
        [extracted] = await _settled(pipeline, owner_id)
        assert extracted.status == StatementStatus.EXTRACTED
        with pytest.raises(StatementNotRetryableError):
            await pipeline.service.retry(owner_id, waiting.id)

        deleted = await http.delete("/banks/bci/password")
        assert deleted.status_code == 204
        banks = await http.get("/banks")
        assert banks.json()[0]["has_password"] is False


async def test_ingest_bytes_runs_inline_and_returns_the_final_view(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])

    view = await pipeline.service.ingest_bytes(
        owner_id, "bci", blank_pdf(), "bill.pdf", StatementSource.WHATSAPP, "wamid.1"
    )
    again = await pipeline.service.ingest_bytes(
        owner_id, "bci", blank_pdf(), "bill.pdf", StatementSource.WHATSAPP, "wamid.2"
    )

    assert view.status == StatementStatus.EXTRACTED
    assert again.id == view.id
    assert pipeline.llm.extractions == 1
    assert len(pipeline.parser.parsed) == 1


async def test_upload_refuses_large_files_and_non_pdfs(pipeline: StatementPipeline) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])

    with pytest.raises(StatementTooLargeError):
        await pipeline.service.upload(owner_id, "bci", b"%PDF" + b"0" * MAX_PDF_BYTES, "x.pdf")
    with pytest.raises(StatementParseError):
        await pipeline.service.upload(owner_id, "bci", b"<html>", "x.pdf")


async def test_sweep_fails_statements_left_in_a_working_status(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    view = await pipeline.service.ingest_bytes(
        owner_id, "bci", blank_pdf(password=PASSWORD), "a.pdf", StatementSource.UPLOAD
    )
    await pipeline.repository.mark(view.id, StatementStatus.PARSED)

    swept_count = await pipeline.service.sweep_unfinished()

    [swept] = await pipeline.service.list_statements(owner_id)
    assert swept_count >= 1
    assert swept.status == StatementStatus.FAILED
    assert swept.error == "restart"
