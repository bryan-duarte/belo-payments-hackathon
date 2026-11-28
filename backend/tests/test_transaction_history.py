from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from clients.accounts import AccountsClient
from clients.belo_gateway import BeloGatewayClient
from contracts.belo import TransactionDirection
from contracts.money import Currency, Money
from contracts.statements import StatementTransaction
from core.db import Pools
from modules.accounts import AccountsService
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from scripts.demo_history import DEMO_HISTORY, HISTORY_DAYS, history_for
from scripts.seed_demo_bank import DEMO_ACCOUNT_BALANCES, seed_bank_for
from tests.fake_statements import statements_client


def _accounts(pools: Pools, statements: list[StatementTransaction] | None = None) -> AccountsClient:
    gateway = BeloGatewayClient(
        BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
    )
    return AccountsClient(AccountsService(gateway, statements_client(statements or [])))


def _card_row(days_ago: int) -> StatementTransaction:
    return StatementTransaction(
        id=uuid4(),
        statement_id=uuid4(),
        bank_slug="galicia",
        card_last4="4321",
        posted_at=(datetime.now(UTC) - timedelta(days=days_ago)).date(),
        description="JUMBO",
        amount=Money(amount=Decimal("45990"), currency=Currency.ARS),
        direction=TransactionDirection.DEBIT,
        installment=None,
    )


def test_history_ends_at_the_demo_balances_and_never_goes_negative() -> None:
    seeded = history_for(uuid4(), DEMO_ACCOUNT_BALANCES)
    assert len(seeded) == len(DEMO_HISTORY)
    assert all(row.balance_after >= 0 for row in seeded)
    for currency, closing in DEMO_ACCOUNT_BALANCES.items():
        last = [row for row in seeded if row.currency is currency][-1]
        assert last.balance_after == closing


async def test_seeded_owner_has_sixty_days_of_history(pools: Pools, owner_id: UUID) -> None:
    transactions = await _accounts(pools).transactions(owner_id, HISTORY_DAYS + 1)
    assert len(transactions) == len(DEMO_HISTORY)
    assert transactions == sorted(transactions, key=lambda t: t.executed_at, reverse=True)
    credits = {t.counterparty for t in transactions if t.direction is TransactionDirection.CREDIT}
    assert "Estudio Contable Sur SRL" in credits
    unknown = [t for t in transactions if t.category == "unknown"]
    assert [(t.counterparty, t.amount.amount) for t in unknown] == [
        ("QPX*DIGITAL SVCS 7781", Decimal("189.000000"))
    ]
    netflix_days = [t.executed_at.date() for t in transactions if t.counterparty == "Netflix"]
    assert len(netflix_days) == 3
    assert len(set(netflix_days)) == 2


async def test_window_filters_old_transactions(pools: Pools, owner_id: UUID) -> None:
    recent = await _accounts(pools).transactions(owner_id, 7)
    cutoff = datetime.now(UTC) - timedelta(days=7)
    assert recent
    assert all(t.executed_at >= cutoff for t in recent)


async def test_seeding_twice_does_not_duplicate_history(pools: Pools, owner_id: UUID) -> None:
    await seed_bank_for(owner_id, pools.product.sessionmaker)
    transactions = await _accounts(pools).transactions(owner_id, HISTORY_DAYS + 1)
    assert len(transactions) == len(DEMO_HISTORY)
    balances = {b.currency: b.available for b in await _accounts(pools).balances(owner_id)}
    assert balances[Currency.USD] == DEMO_ACCOUNT_BALANCES[Currency.USD]


async def test_history_merges_the_card_statement_rows(pools: Pools, owner_id: UUID) -> None:
    recent, too_old = _card_row(3), _card_row(HISTORY_DAYS + 30)
    accounts = _accounts(pools, [recent, too_old])
    transactions = await accounts.transactions(owner_id, HISTORY_DAYS + 1)
    assert len(transactions) == len(DEMO_HISTORY) + 1
    assert transactions == sorted(transactions, key=lambda t: t.executed_at, reverse=True)
    [card] = [t for t in transactions if t.account_id == "stmt:galicia:4321"]
    assert card.transaction_id == f"stmt:{recent.id}"
    assert card.counterparty == "JUMBO"
    assert card.balance_after is None
    assert card.executed_at.date() == recent.posted_at
    balances = await accounts.balances(owner_id)
    assert all(not b.account_id.startswith("stmt:") for b in balances)
    assert await accounts.find_balance(owner_id, card.account_id) is None
