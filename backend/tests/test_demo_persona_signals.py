"""The demo account tells one story: the persona's statements and her simulated Belo account."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4

import pytest

from clients.belo_gateway import BeloGatewayClient
from contracts.accounts import statement_account_id
from contracts.advisor import SuggestionKind, SuggestionSeverity
from contracts.belo import BeloTransaction, TransactionDirection
from contracts.money import Currency, Money
from core.db import Pools
from modules.advisor.detectors import ScanContext, run_detectors
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.demo_mode.persona import (
    CHATGPT,
    SPOTIFY,
    SPOTIFY_NEW,
    SPOTIFY_OLD,
    SUSPICIOUS,
    build_statements,
)
from scripts.demo_history import PERSONA_HISTORY, history_for
from scripts.seed_demo_bank import DEMO_ACCOUNT_BALANCES, seed_persona_bank_for

SCAN_WINDOW_DAYS = 60
STATEMENT_ROW_TIME = time(12, tzinfo=UTC)
CARD_SUBSCRIPTIONS = ("netflix", "spotify", "icloud", "apple", "enel")


def _statement_rows(today: date) -> list[BeloTransaction]:
    """Card statement lines as the advisor reads them (modules/accounts)."""
    return [
        BeloTransaction(
            transaction_id=f"stmt:{uuid4()}",
            account_id=statement_account_id(statement.bank_slug, statement.card_last4),
            counterparty=line.description,
            direction=TransactionDirection.DEBIT,
            amount=Money(amount=line.amount, currency=Currency(line.currency)),
            category=None,
            balance_after=None,
            executed_at=datetime.combine(line.posted_at, STATEMENT_ROW_TIME),
        )
        for statement in build_statements(today)
        if statement.card_last4 is not None
        for line in statement.lines
        if line.amount > 0
    ]


def _belo_rows(now: datetime) -> list[BeloTransaction]:
    return [
        BeloTransaction(
            transaction_id=seeded.reference,
            account_id=f"{seeded.currency.value.lower()}-main",
            counterparty=seeded.counterparty,
            direction=seeded.direction,
            amount=Money(amount=seeded.amount, currency=seeded.currency),
            category=seeded.category,
            balance_after=seeded.balance_after,
            executed_at=seeded.executed_at,
        )
        for seeded in history_for(uuid4(), DEMO_ACCOUNT_BALANCES, now, PERSONA_HISTORY)
    ]


@pytest.mark.parametrize("today", [date(2026, 12, 1), date(2026, 12, 20), date(2027, 3, 26)])
def test_the_advisor_surfaces_every_signal_planted_in_the_persona(today: date) -> None:
    now = datetime.combine(today, time(15, tzinfo=UTC))
    history = [*_statement_rows(today), *_belo_rows(now)]
    window = [t for t in history if t.executed_at >= now - timedelta(days=SCAN_WINDOW_DAYS)]
    drafts = run_detectors(
        ScanContext(now=now, transactions=window, history=history, balances=[], cards=[])
    )
    by_kind: dict[SuggestionKind, list[str]] = {}
    for draft in drafts:
        by_kind.setdefault(draft.kind, []).append(draft.title)

    assert by_kind[SuggestionKind.DUPLICATE_CHARGE] == ["NETFLIX.COM te cobró dos veces"]
    [unknown] = [d for d in drafts if d.kind is SuggestionKind.UNKNOWN_MERCHANT]
    assert SUSPICIOUS in unknown.insight and unknown.severity is SuggestionSeverity.HIGH
    assert by_kind[SuggestionKind.PRICE_INCREASE] == [
        f"{SPOTIFY} subió de {SPOTIFY_OLD:,} CLP a {SPOTIFY_NEW:,} CLP".replace(",", ".")
    ]
    assert by_kind[SuggestionKind.FOREIGN_CURRENCY_CHARGE] == [
        f"{CHATGPT} te cobra 20,00 USD al mes"
    ]


def test_the_persona_belo_account_does_not_contradict_her_statements() -> None:
    rows = _belo_rows(datetime.now(UTC))
    names = " ".join(row.counterparty.lower() for row in rows)
    assert not any(name in names for name in CARD_SUBSCRIPTIONS)
    assert all(row.category != "unknown" for row in rows)
    for currency, closing in DEMO_ACCOUNT_BALANCES.items():
        mine = [row for row in rows if row.amount.currency is currency]
        assert all(row.balance_after is not None and row.balance_after >= 0 for row in mine)
        assert mine[-1].balance_after == closing


async def test_a_demo_account_gets_the_persona_belo_account(pools: Pools, user_id: UUID) -> None:
    await seed_persona_bank_for(user_id, pools.product.sessionmaker)
    gateway = BeloGatewayClient(
        BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
    )
    rows = await gateway.list_transactions(user_id, datetime.now(UTC) - timedelta(days=90))
    assert {row.counterparty for row in rows} == {p.counterparty for p in PERSONA_HISTORY}
