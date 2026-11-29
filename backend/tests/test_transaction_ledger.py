import json
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from api.deps import get_current_user
from api.routers.statements import statements_router
from clients.accounts import AccountsClient
from clients.statements import StatementsClient
from contracts.auth import CurrentUser
from contracts.belo import BeloTransaction, TransactionDirection
from contracts.money import Currency, Money
from contracts.statements import (
    BELO_BANK_SLUG,
    ExternalTransaction,
    StatementSource,
    StatementStatus,
    TransactionQuery,
    TransactionSource,
)
from core.db import Pools
from modules.accounts.service import AccountsService
from modules.agent.agent import _reports_error
from modules.agent.history_tools import HistoryTools
from modules.statements import StatementNotFoundError, pdf_crypto
from tests.fake_statement_pipeline import MAX_PDF_BYTES, StatementPipeline, build_pipeline
from tests.statement_pdfs import blank_pdf

PASSWORD = "12345678"


@pytest.fixture
def pipeline(pools: Pools) -> StatementPipeline:
    return build_pipeline(pools)


class FakeGateway:
    def __init__(self, rows: list[BeloTransaction], fails: bool = False) -> None:
        self.rows = rows
        self.fails = fails

    async def list_transactions(self, owner_id: UUID, since: datetime) -> list[BeloTransaction]:
        if self.fails:
            raise ConnectionError("belo is down")
        return [row for row in self.rows if row.executed_at >= since]


def _belo_row(transaction_id: str, counterparty: str, amount: str) -> BeloTransaction:
    return BeloTransaction(
        transaction_id=transaction_id,
        account_id="belo-clp-1",
        counterparty=counterparty,
        direction=TransactionDirection.DEBIT,
        amount=Money(amount=Decimal(amount), currency=Currency.CLP),
        category="servicios",
        balance_after=None,
        executed_at=datetime.now(UTC),
    )


def _accounts(pipeline: StatementPipeline, gateway: FakeGateway) -> AccountsService:
    return AccountsService(gateway, StatementsClient(pipeline.service))  # type: ignore[arg-type]


async def _extracted_statement(pipeline: StatementPipeline, owner_id: UUID) -> UUID:
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    await pipeline.repository.set_password(owner_id, "bci", pipeline.cipher.encrypt(PASSWORD))
    view = await pipeline.service.ingest_bytes(
        owner_id, "bci", blank_pdf(password=PASSWORD), "oct.pdf", StatementSource.UPLOAD
    )
    assert view.status == StatementStatus.EXTRACTED
    return view.id


def _app(pipeline: StatementPipeline, accounts: AccountsService, owner_id: UUID) -> FastAPI:
    app = FastAPI()
    app.include_router(statements_router)
    app.state.clients = SimpleNamespace(
        statements=StatementsClient(pipeline.service), accounts=AccountsClient(accounts)
    )
    app.state.settings = SimpleNamespace(onboarding=SimpleNamespace(max_pdf_bytes=MAX_PDF_BYTES))
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=owner_id, email="owner@example.com"
    )
    return app


async def test_statement_rows_and_belo_rows_share_one_ledger_with_their_source(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    statement_id = await _extracted_statement(pipeline, owner_id)
    gateway = FakeGateway([_belo_row("tx-1", "ENEL", "32000"), _belo_row("tx-2", "JUMBO", "1000")])
    accounts = _accounts(pipeline, gateway)
    transport = httpx.ASGITransport(app=_app(pipeline, accounts, owner_id))

    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        everything = (await http.get("/transactions")).json()
        await http.get("/transactions")
        only_belo = (await http.get("/transactions", params={"source": "belo"})).json()
        jumbo = (await http.get("/transactions", params={"text": "jum"})).json()

    assert everything["matched_count"] == 4
    assert {(row["source"], row["description"]) for row in everything["transactions"]} == {
        ("statement", "JUMBO"),
        ("statement", "NETFLIX"),
        ("belo", "ENEL"),
        ("belo", "JUMBO"),
    }
    statement_rows = [row for row in everything["transactions"] if row["source"] == "statement"]
    assert {row["statement_id"] for row in statement_rows} == {str(statement_id)}
    assert {row["source_ref"] for row in statement_rows} == {str(statement_id)}
    assert {(item["source"], item["count"]) for item in everything["sources"]} == {
        ("belo", 2),
        ("statement", 2),
    }
    assert only_belo["matched_count"] == 2
    assert all(row["bank_slug"] == BELO_BANK_SLUG for row in only_belo["transactions"])
    assert all(row["statement_id"] is None for row in only_belo["transactions"])
    assert jumbo["matched_count"] == 2
    [clp_debits] = jumbo["totals"]
    assert Decimal(clp_debits["amount"]) == Decimal("46990")


async def test_statement_history_for_memories_still_reads_only_statement_rows(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await _extracted_statement(pipeline, owner_id)
    await _accounts(pipeline, FakeGateway([_belo_row("tx-1", "ENEL", "32000")])).sync_belo_history(
        owner_id
    )

    rows = await pipeline.service.transactions_since(owner_id, date(2000, 1, 1))

    assert {row.description for row in rows} == {"JUMBO", "NETFLIX"}


async def test_a_belo_row_is_stored_once_and_belo_downtime_keeps_the_ledger(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    gateway = FakeGateway([_belo_row("tx-1", "ENEL", "32000")])
    accounts = _accounts(pipeline, gateway)

    first = await accounts.sync_belo_history(owner_id)
    second = await accounts.sync_belo_history(owner_id)
    gateway.fails = True
    while_down = await accounts.sync_belo_history(owner_id)

    found = await pipeline.service.search_transactions(owner_id, TransactionQuery())
    assert (first, second, while_down) == (1, 0, 0)
    assert found.matched_count == 1
    assert found.transactions[0].source is TransactionSource.BELO
    assert found.transactions[0].source_ref == "tx-1"
    assert found.transactions[0].category == "servicios"


async def test_ledger_is_scoped_to_its_owner(pipeline: StatementPipeline) -> None:
    owner_id, other_id = uuid4(), uuid4()
    statement_id = await _extracted_statement(pipeline, owner_id)
    await pipeline.service.record_external(
        owner_id,
        BELO_BANK_SLUG,
        [
            ExternalTransaction(
                source=TransactionSource.BELO,
                source_ref="tx-9",
                account_ref=None,
                posted_at=date(2026, 10, 1),
                description="ENEL",
                amount=Money(amount=Decimal("1"), currency=Currency.CLP),
                direction=TransactionDirection.DEBIT,
                category=None,
            )
        ],
    )

    found = await pipeline.service.search_transactions(other_id, TransactionQuery())

    assert found.matched_count == 0
    with pytest.raises(StatementNotFoundError):
        await pipeline.service.statement_detail(other_id, statement_id)
    with pytest.raises(StatementNotFoundError):
        await pipeline.service.statement_pdf(other_id, statement_id)


async def test_statement_detail_and_pdf_open_with_the_saved_password(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    statement_id = await _extracted_statement(pipeline, owner_id)
    accounts = _accounts(pipeline, FakeGateway([]))
    transport = httpx.ASGITransport(app=_app(pipeline, accounts, owner_id))

    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        detail = (await http.get(f"/statements/{statement_id}")).json()
        pdf = await http.get(f"/statements/{statement_id}/pdf")
        await http.delete("/banks/bci/password")
        locked = await http.get(f"/statements/{statement_id}/pdf")

    assert detail["bank_name"] == "BCI"
    assert detail["has_pdf"] is True
    assert detail["statement"]["card_last4"] == "4321"
    assert [row["description"] for row in detail["transactions"]] == ["NETFLIX", "JUMBO"]
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["x-pdf-locked"] == "false"
    assert not pdf_crypto.is_encrypted(pdf.content)
    assert locked.headers["x-pdf-locked"] == "true"
    assert pdf_crypto.is_encrypted(locked.content)


async def test_history_tool_returns_rows_with_source_and_totals(
    pipeline: StatementPipeline,
) -> None:
    owner_id = uuid4()
    await _extracted_statement(pipeline, owner_id)
    accounts = _accounts(pipeline, FakeGateway([_belo_row("tx-1", "NETFLIX", "8990")]))
    deps = SimpleNamespace(
        statements=StatementsClient(pipeline.service), accounts=AccountsClient(accounts)
    )
    state = SimpleNamespace(owner_id=owner_id, run_id=uuid4())
    tools = HistoryTools(state, deps)  # type: ignore[arg-type]

    found = json.loads(await tools.search_transaction_history(text="netflix", since="2000-01-01"))
    statements = json.loads(await tools.list_statements())
    invalid = json.loads(await tools.search_transaction_history(since="ayer"))

    assert found["matched_count"] == 2
    assert {row["source"] for row in found["transactions"]} == {"statement", "belo"}
    assert Decimal(found["totals"][0]["amount"]) == Decimal("17980")
    assert statements[0]["card_last4"] == "4321"
    assert invalid["error"] == "invalid_filter"


@pytest.mark.parametrize(
    ("output", "is_error"),
    [
        ('{"error": "invalid_filter"}', True),
        ('[{"id": "1", "error": null}]', False),
        ('{"transactions": [{"error": "nested"}], "matched_count": 1}', False),
        ('{"error": null}', False),
        ('plain text that mentions "error"', False),
    ],
)
def test_only_a_top_level_error_marks_a_tool_as_failed(output: str, is_error: bool) -> None:
    assert _reports_error(output) is is_error
