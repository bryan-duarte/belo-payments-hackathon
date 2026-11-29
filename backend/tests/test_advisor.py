from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from clients.accounts import AccountsClient
from clients.agent import AgentClient
from clients.auth import AuthClient
from clients.belo_gateway import BeloGatewayClient
from clients.cards import CardsClient
from contracts.accounts import AccountBalance
from contracts.advisor import (
    ScanTrigger,
    SuggestionActionKind,
    SuggestionKind,
    SuggestionSeverity,
    SuggestionStatus,
)
from contracts.agent import RunStatus, RunView
from contracts.belo import BeloTransaction, TransactionDirection
from contracts.cards import CardView
from contracts.events import DomainEventType
from contracts.inbox import InboxItemKind
from contracts.money import Currency, Money
from core.config import AdvisorSettings
from core.db import Pools
from modules.accounts import AccountsService
from modules.advisor import (
    AdvisorDependencies,
    AdvisorService,
    SuggestionNotFoundError,
    SuggestionsRepository,
    SuggestionStateError,
)
from modules.advisor.detectors import (
    ScanContext,
    detect_duplicate_charges,
    detect_upcoming_bills,
    recurring_charges,
)
from modules.advisor.scheduler import AdvisorScheduler
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.cards import CardsService
from tests.event_recorder import EventRecorder
from tests.fake_statements import statements_client


class FakeAgentService:
    def __init__(self, fail: bool = False) -> None:
        self.instructions: list[str] = []
        self._fail = fail

    async def start_run(self, owner_id: UUID, instruction: str) -> RunView:
        if self._fail:
            raise RuntimeError("agent is down")
        self.instructions.append(instruction)
        return RunView(
            id=uuid4(),
            instruction=instruction,
            status=RunStatus.QUEUED,
            summary=None,
            limit_hit=None,
            operation_id=None,
            created_at=datetime.now(UTC),
        )


class FakeAuthService:
    def __init__(self, owner_ids: list[UUID]) -> None:
        self._owner_ids = owner_ids

    async def list_user_ids(self) -> list[UUID]:
        return self._owner_ids


class Harness:
    def __init__(self, pools: Pools, owner_id: UUID, agent_fails: bool = False) -> None:
        gateway = BeloGatewayClient(
            BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
        )
        self.recorder = EventRecorder()
        self.agent = FakeAgentService(fail=agent_fails)
        self.cards = CardsClient(CardsService(gateway))
        self.repository = SuggestionsRepository(pools.product.sessionmaker)
        self.service = AdvisorService(
            AdvisorDependencies(
                repository=self.repository,
                accounts=AccountsClient(AccountsService(gateway, statements_client())),
                cards=self.cards,
                agent=AgentClient(self.agent),  # type: ignore[arg-type]
                events=self.recorder.client,
                auth=AuthClient(FakeAuthService([owner_id])),  # type: ignore[arg-type]
            ),
            AdvisorSettings(schedule_enabled=False),
        )


async def test_scan_raises_the_seeded_findings(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    result = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    by_kind: dict[SuggestionKind, list] = {}
    for suggestion in result.created:
        by_kind.setdefault(suggestion.kind, []).append(suggestion)

    [duplicate] = by_kind[SuggestionKind.DUPLICATE_CHARGE]
    assert "Netflix" in duplicate.title
    assert duplicate.action.kind is SuggestionActionKind.AGENT_RUN
    assert duplicate.action.label == "Pedir a Netflix un reembolso"
    assert duplicate.action.card_id is None
    assert duplicate.evidence[1] in (duplicate.action.instruction or "")
    assert "Redacta una solicitud de reembolso a Netflix" in (duplicate.action.instruction or "")
    assert len(duplicate.evidence) == 2

    [unknown] = by_kind[SuggestionKind.UNKNOWN_MERCHANT]
    assert "189,00 USD" in unknown.title
    assert unknown.severity is SuggestionSeverity.HIGH
    assert unknown.action.card_id == "card-1"

    bills = {s.title: s for s in by_kind[SuggestionKind.UPCOMING_BILL]}
    rent = next(s for title, s in bills.items() if "Arriendo depto Providencia" in title)
    assert rent.action.kind is SuggestionActionKind.AGENT_RUN
    assert "Paga 680.000 CLP a Arriendo depto Providencia" in (rent.action.instruction or "")
    assert not any("Smart Fit" in title for title in bills)
    utility = next(s for title, s in bills.items() if "Enel" in title)
    assert utility.action.kind is SuggestionActionKind.AGENT_RUN
    assert "Paga 38.500 CLP a Enel desde la cuenta clp-main" in (utility.action.instruction or "")

    [subscriptions] = by_kind[SuggestionKind.SUBSCRIPTIONS_REVIEW]
    assert subscriptions.title.startswith("3 suscripciones te cuestan 30,97 USD")

    assert all(s.status is SuggestionStatus.OPEN for s in result.created)
    assert all(s.trigger is ScanTrigger.MANUAL for s in result.created)
    assert harness.recorder.types() == [DomainEventType.SUGGESTION_CREATED] * len(result.created)
    assert {e.subject_id for e in harness.recorder.published} == {s.id for s in result.created}


async def test_rescanning_does_not_duplicate_suggestions(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    first = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    second = await harness.service.scan(owner_id, ScanTrigger.SCHEDULED)
    assert second.created == []
    assert second.already_known == len(first.created)
    stored = await harness.service.list_suggestions(owner_id, SuggestionStatus.OPEN)
    assert len(stored) == len(first.created)
    assert len(harness.recorder.published) == len(first.created)


async def test_dismissed_suggestion_is_not_raised_again(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    first = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    dismissed = await harness.service.dismiss(owner_id, first.created[0].id)
    assert dismissed.status is SuggestionStatus.DISMISSED
    assert dismissed.resolved_at is not None
    again = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    assert again.created == []


async def test_accepting_freeze_suggestion_freezes_the_card(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    result = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    unknown = next(s for s in result.created if s.kind is SuggestionKind.UNKNOWN_MERCHANT)
    accepted = await harness.service.accept(owner_id, unknown.id)
    assert accepted.status is SuggestionStatus.ACCEPTED
    [card] = await harness.cards.list_cards(owner_id)
    assert card.frozen
    with pytest.raises(SuggestionStateError):
        await harness.service.accept(owner_id, unknown.id)


async def test_accepting_payment_suggestion_starts_an_agent_run(
    pools: Pools, owner_id: UUID
) -> None:
    harness = Harness(pools, owner_id)
    result = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    pay = next(s for s in result.created if s.action.kind is SuggestionActionKind.AGENT_RUN)
    accepted = await harness.service.accept(owner_id, pay.id)
    assert accepted.run_id is not None
    assert harness.agent.instructions == [pay.action.instruction]


async def test_failed_action_reopens_the_suggestion(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id, agent_fails=True)
    result = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    pay = next(s for s in result.created if s.action.kind is SuggestionActionKind.AGENT_RUN)
    with pytest.raises(RuntimeError):
        await harness.service.accept(owner_id, pay.id)
    reopened = await harness.repository.get(owner_id, pay.id)
    assert reopened is not None
    assert reopened.status is SuggestionStatus.OPEN


async def test_suggestions_are_scoped_to_their_owner(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    result = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    assert await harness.service.list_suggestions(uuid4(), None) == []
    with pytest.raises(Exception, match=str(result.created[0].id)):
        await harness.service.dismiss(uuid4(), result.created[0].id)


async def test_scheduled_scan_runs_once_across_replicas(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    async with harness.repository.scheduled_scan_lock() as acquired:
        assert acquired
        assert await harness.service.scan_everyone() == 0
    assert await harness.service.scan_everyone() == 1
    stored = await harness.service.list_suggestions(owner_id, None)
    assert stored
    assert all(s.trigger is ScanTrigger.SCHEDULED for s in stored)


async def test_scheduler_starts_only_when_enabled() -> None:
    async def job() -> None:
        return None

    disabled = AdvisorScheduler(AdvisorSettings(schedule_enabled=False), job)
    disabled.start()
    assert not disabled.running
    enabled = AdvisorScheduler(AdvisorSettings(schedule_enabled=True), job)
    enabled.start()
    assert enabled.running
    enabled.stop()
    assert not enabled.running


NOW = datetime(2026, 11, 28, 18, tzinfo=UTC)


def _debit(
    counterparty: str,
    amount: str,
    days_ago: float,
    category: str | None,
    account_id: str = "usd-main",
) -> BeloTransaction:
    return BeloTransaction(
        transaction_id=str(uuid4()),
        account_id=account_id,
        counterparty=counterparty,
        direction=TransactionDirection.DEBIT,
        amount=Money(amount=Decimal(amount), currency=Currency.USD),
        category=category,
        balance_after=Decimal(100),
        executed_at=NOW - timedelta(days=days_ago),
    )


def _context(
    transactions: list[BeloTransaction], cards: list[CardView] | None = None
) -> ScanContext:
    return ScanContext(now=NOW, transactions=transactions, balances=[], cards=cards or [])


def test_same_amount_a_month_apart_is_not_a_duplicate() -> None:
    monthly = [_debit("Spotify", "11.99", 40, "subscriptions"), _debit("Spotify", "11.99", 10, "s")]
    assert detect_duplicate_charges(_context(monthly)) == []
    twice = [_debit("Spotify", "11.99", 10, "s"), _debit("Spotify", "11.99", 9.9, "s")]
    [draft] = detect_duplicate_charges(_context(twice))
    assert draft.action.kind is SuggestionActionKind.AGENT_RUN


def test_recurrence_ignores_same_day_repeats_and_irregular_gaps() -> None:
    charges = [
        _debit("Netflix", "15.99", 52, "subscriptions"),
        _debit("Netflix", "15.99", 22, "subscriptions"),
        _debit("Netflix", "15.99", 21.99, "subscriptions"),
        _debit("Gym", "30", 50, "sport"),
        _debit("Gym", "30", 40, "sport"),
    ]
    [netflix] = recurring_charges(_context(charges))
    assert netflix.counterparty == "Netflix"
    assert len(netflix.occurrences) == 2
    assert netflix.next_due.date() == (NOW + timedelta(days=8)).date()
    assert detect_upcoming_bills(_context(charges)) == []


def test_statement_rows_never_get_a_belo_action() -> None:
    card_account = "stmt:galicia:4321"
    belo_card = CardView(card_id="card-1", label="Belo Visa", last4="1111", frozen=False)
    twice = [
        _debit("JUMBO", "45", 10, None, card_account),
        _debit("JUMBO", "45", 9.9, None, card_account),
    ]
    [duplicate] = detect_duplicate_charges(_context(twice, [belo_card]))
    assert duplicate.action.kind is SuggestionActionKind.AGENT_RUN
    assert duplicate.action.card_id is None
    gym = [_debit("Gym", "30", days, "sport", card_account) for days in (57, 27)]
    assert [c.counterparty for c in recurring_charges(_context(gym))] == ["Gym"]
    assert detect_upcoming_bills(_context(gym)) == []
    belo_gym = [_debit("Gym", "30", days, "sport") for days in (57, 27)]
    [bill] = detect_upcoming_bills(_context(belo_gym))
    assert bill.action.kind is SuggestionActionKind.AGENT_RUN


def test_a_bill_larger_than_the_balance_asks_for_a_top_up() -> None:
    rent = [_debit("Landlord", "650", days, "rent") for days in (57, 27)]
    balances = [
        AccountBalance(account_id="usd-main", currency=Currency.USD, available=Decimal(250))
    ]
    context = ScanContext(now=NOW, transactions=rent, balances=balances, cards=[])

    [bill] = detect_upcoming_bills(context)

    assert bill.severity is SuggestionSeverity.HIGH
    assert bill.action.kind is SuggestionActionKind.ACKNOWLEDGE
    assert "Te faltan 400,00 USD" in bill.insight


async def test_open_suggestions_feed_the_inbox(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    result = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    await harness.service.dismiss(owner_id, result.created[0].id)
    items = await harness.service.list_open_inbox_items(owner_id)
    assert {item.id for item in items} == {s.id for s in result.created[1:]}
    assert all(item.kind is InboxItemKind.SUGGESTION for item in items)
    high = {s.id for s in result.created[1:] if s.severity is SuggestionSeverity.HIGH}
    assert {item.id for item in items if item.needs_you} == high


async def test_get_returns_one_suggestion_for_its_owner(pools: Pools, owner_id: UUID) -> None:
    harness = Harness(pools, owner_id)
    result = await harness.service.scan(owner_id, ScanTrigger.MANUAL)
    first = result.created[0]
    assert await harness.service.get(owner_id, first.id) == first
    with pytest.raises(SuggestionNotFoundError):
        await harness.service.get(uuid4(), first.id)
