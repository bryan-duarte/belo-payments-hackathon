from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from clients.financial_memory import FinancialMemoryClient
from clients.statements import StatementsClient
from contracts.agent import RunPurpose, RunStatus, RunView
from contracts.calendar import (
    BeloOrder,
    CalendarItem,
    CalendarItemDraft,
    CalendarItemKind,
    CalendarItemStatus,
    CalendarItemUpdate,
    Offer,
)
from contracts.money import Currency, Money
from core.config import CalendarSettings
from core.db import Pools
from modules.calendar import (
    CalendarDependencies,
    CalendarItemNotFoundError,
    CalendarItemStateError,
    CalendarRepository,
    CalendarService,
    PlannedDateOutOfRangeError,
)
from tests.test_calendar_planner import profile, statement

SETTINGS = CalendarSettings(timezone="America/Santiago")


class FakeFinancialMemory:
    async def profile(self, owner_id: UUID):
        return profile()

    async def facts(self, owner_id: UUID):
        return profile().facts


class FakeStatements:
    def __init__(self, copies: int = 1) -> None:
        due = date.today() + timedelta(days=15)
        self.statements = [
            statement().model_copy(update={"id": uuid4(), "due_date": due}) for _ in range(copies)
        ]

    async def list_statements(self, owner_id: UUID):
        return self.statements


class FakeLauncher:
    def __init__(self) -> None:
        self.launched: list[CalendarItem] = []

    async def launch_calendar_run(self, item: CalendarItem) -> UUID:
        self.launched.append(item)
        return uuid4()

    async def runs_for_items(self, owner_id: UUID, item_ids: list[UUID]) -> list[RunView]:
        return []


def _service(
    pools: Pools, statements: FakeStatements | None = None
) -> tuple[CalendarService, CalendarRepository]:
    repository = CalendarRepository(pools.product.sessionmaker)
    service = CalendarService(
        CalendarDependencies(
            repository=repository,
            financial_memory=FinancialMemoryClient(FakeFinancialMemory()),  # type: ignore[arg-type]
            statements=StatementsClient(statements or FakeStatements()),  # type: ignore[arg-type]
            settings=SETTINGS,
        )
    )
    return service, repository


async def _weekly_research(
    repository: CalendarRepository,
    owner_id: UUID,
    start: datetime,
    details: dict | None = None,
):
    return await repository.upsert(
        owner_id,
        CalendarItemDraft(
            kind=CalendarItemKind.RESEARCH,
            title="Find promos for McDonald's",
            subject_key="mcdonalds",
            next_run_at=start,
            frequency_days=7,
            source="planner",
            fingerprint="research#mcdonalds",
            details={"query": {"merchant": "McDonald's"}} if details is None else details,
        ),
    )


async def test_plan_stores_the_items_once(pools: Pools) -> None:
    service, _ = _service(pools)
    owner_id = uuid4()
    first = await service.plan(owner_id)
    second = await service.plan(owner_id)
    assert sorted(item.kind for item in first) == sorted(
        [CalendarItemKind.SUBSCRIPTION, CalendarItemKind.RESEARCH, CalendarItemKind.RESEARCH]
        + [CalendarItemKind.CARD_STATEMENT]
    )
    assert {item.id for item in first} == {item.id for item in second}


async def test_a_six_week_window_shows_six_weekly_research_runs(pools: Pools) -> None:
    service, repository = _service(pools)
    owner_id = uuid4()
    start = date(2027, 1, 4)
    await _weekly_research(repository, owner_id, datetime(2027, 1, 4, 12, tzinfo=UTC))
    window = await service.window(owner_id, start, start + timedelta(days=41))
    runs = [entry for entry in window.entries if entry.marker == "run"]
    assert len(runs) == 6


async def test_patching_the_frequency_moves_the_next_occurrences(pools: Pools) -> None:
    service, repository = _service(pools)
    owner_id = uuid4()
    start = date(2027, 1, 4)
    item = await _weekly_research(repository, owner_id, datetime(2027, 1, 4, 12, tzinfo=UTC))
    await service.update(owner_id, item.id, CalendarItemUpdate(frequency_days=14))
    window = await service.window(owner_id, start, start + timedelta(days=41))
    assert [entry.on for entry in window.entries] == [
        date(2027, 1, 4),
        date(2027, 1, 18),
        date(2027, 2, 1),
    ]


async def test_a_due_research_item_starts_one_run_and_moves_its_next_date(
    pools: Pools, user_id: UUID
) -> None:
    service, repository = _service(pools)
    owner_id = user_id
    due = datetime.now(UTC) - timedelta(hours=1)
    item = await _weekly_research(repository, owner_id, due)
    assert await service.dispatch_due() == 0
    launcher = FakeLauncher()
    service.bind_launcher(launcher)
    await service.dispatch_due()
    assert item.id in {launched.id for launched in launcher.launched}
    stored = await service.item(owner_id, item.id)
    assert stored.last_run_id is not None
    assert stored.next_run_at is not None and stored.next_run_at > datetime.now(UTC)
    await service.dispatch_due()
    assert [launched.id for launched in launcher.launched].count(item.id) == 1


async def test_a_due_item_of_an_unknown_owner_is_never_claimed(pools: Pools) -> None:
    service, repository = _service(pools)
    ghost_owner_id = uuid4()
    due = datetime.now(UTC) - timedelta(hours=1)
    item = await _weekly_research(repository, ghost_owner_id, due)
    launcher = FakeLauncher()
    service.bind_launcher(launcher)
    await service.dispatch_due()
    assert item.id not in {launched.id for launched in launcher.launched}


async def test_a_due_research_item_without_a_query_fails_instead_of_running(
    pools: Pools, user_id: UUID
) -> None:
    service, repository = _service(pools)
    owner_id = user_id
    due = datetime.now(UTC) - timedelta(hours=1)
    item = await _weekly_research(repository, owner_id, due, details={})
    launcher = FakeLauncher()
    service.bind_launcher(launcher)
    await service.dispatch_due()
    assert item.id not in {launched.id for launched in launcher.launched}
    assert (await service.item(owner_id, item.id)).status is CalendarItemStatus.FAILED


async def test_a_card_statement_run_waits_for_its_result(pools: Pools) -> None:
    service, _ = _service(pools)
    owner_id = uuid4()
    [card] = [i for i in await service.plan(owner_id) if i.kind is CalendarItemKind.CARD_STATEMENT]
    launcher = FakeLauncher()
    service.bind_launcher(launcher)
    run_id = await service.run_now(owner_id, card.id)
    assert (await service.item(owner_id, card.id)).status is CalendarItemStatus.RUNNING
    await service.finish_run(owner_id, card.id, run_id, failed=True)
    assert (await service.item(owner_id, card.id)).status is CalendarItemStatus.FAILED


async def test_a_subscription_never_runs_or_gets_paid(pools: Pools) -> None:
    service, _ = _service(pools)
    owner_id = uuid4()
    [subscription] = [
        item for item in await service.plan(owner_id) if item.kind is CalendarItemKind.SUBSCRIPTION
    ]
    service.bind_launcher(FakeLauncher())
    with pytest.raises(CalendarItemStateError):
        await service.run_now(owner_id, subscription.id)
    with pytest.raises(CalendarItemStateError):
        await service.mark_paid(owner_id, subscription.id)


async def test_offers_appear_on_their_day(pools: Pools) -> None:
    service, repository = _service(pools)
    owner_id = uuid4()
    research = await _weekly_research(repository, owner_id, datetime(2027, 1, 4, 12, tzinfo=UTC))
    offer = Offer(
        title="2x1 on Tuesday with BCI",
        source_url="https://example.cl/promo",
        requires="Tarjeta BCI",
        discount="2x1",
        valid_on=date(2027, 1, 5),
        valid_until=None,
    )
    await service.add_offers(owner_id, research.id, [offer, offer])
    window = await service.window(owner_id, date(2027, 1, 5), date(2027, 1, 5))
    assert [entry.marker for entry in window.entries] == ["offer"]


class HistoryLauncher(FakeLauncher):
    def __init__(self, runs: list[RunView]) -> None:
        super().__init__()
        self.runs = runs

    async def runs_for_items(self, owner_id: UUID, item_ids: list[UUID]) -> list[RunView]:
        return [run for run in self.runs if run.calendar_item_id in item_ids]


def _run(item_id: UUID, created_at: datetime, status: RunStatus = RunStatus.COMPLETED) -> RunView:
    return RunView(
        id=uuid4(),
        instruction="Find promos",
        status=status,
        summary=None,
        limit_hit=None,
        operation_id=None,
        created_at=created_at,
        purpose=RunPurpose.RESEARCH,
        calendar_item_id=item_id,
    )


async def test_the_run_history_lists_every_run_of_the_item_newest_first(pools: Pools) -> None:
    service, repository = _service(pools)
    owner_id = uuid4()
    item = await _weekly_research(repository, owner_id, datetime(2027, 1, 4, 12, tzinfo=UTC))
    weeks = [datetime(2026, 1, 5, tzinfo=UTC) + timedelta(weeks=week) for week in range(60)]
    service.bind_launcher(
        HistoryLauncher([_run(item.id, at) for at in weeks] + [_run(uuid4(), weeks[0])])
    )
    runs = await service.runs(owner_id, item.id)
    assert [run.created_at for run in runs] == sorted(weeks, reverse=True)


async def test_the_run_history_of_another_owner_item_is_not_found(pools: Pools) -> None:
    service, repository = _service(pools)
    item = await _weekly_research(repository, uuid4(), datetime(2027, 1, 4, 12, tzinfo=UTC))
    service.bind_launcher(HistoryLauncher([]))
    with pytest.raises(CalendarItemNotFoundError):
        await service.runs(uuid4(), item.id)


async def _planned_card(service: CalendarService, owner_id: UUID) -> CalendarItem:
    items = await service.plan(owner_id)
    [card] = [item for item in items if item.kind is CalendarItemKind.CARD_STATEMENT]
    return card


@pytest.mark.parametrize("days_from_due", [1, 60])
async def test_a_card_cannot_be_planned_after_its_due_date(
    pools: Pools, days_from_due: int
) -> None:
    service, _ = _service(pools)
    owner_id = uuid4()
    card = await _planned_card(service, owner_id)
    late = card.due_date + timedelta(days=days_from_due)

    with pytest.raises(PlannedDateOutOfRangeError):
        await service.update(owner_id, card.id, CalendarItemUpdate(planned_date=late))

    assert (await service.item(owner_id, card.id)).planned_date == card.planned_date


async def test_a_card_cannot_be_planned_in_the_past(pools: Pools) -> None:
    service, _ = _service(pools)
    owner_id = uuid4()
    card = await _planned_card(service, owner_id)

    with pytest.raises(PlannedDateOutOfRangeError):
        await service.update(owner_id, card.id, CalendarItemUpdate(planned_date=date(2020, 1, 1)))

    assert (await service.item(owner_id, card.id)).next_run_at == card.next_run_at


async def test_a_card_can_be_planned_on_its_due_date(pools: Pools) -> None:
    service, _ = _service(pools)
    owner_id = uuid4()
    card = await _planned_card(service, owner_id)

    moved = await service.update(owner_id, card.id, CalendarItemUpdate(planned_date=card.due_date))

    assert moved.planned_date == card.due_date


async def test_two_copies_of_one_statement_make_one_card_item(pools: Pools) -> None:
    service, _ = _service(pools, FakeStatements(copies=2))
    owner_id = uuid4()

    items = await service.plan(owner_id)

    cards = [item for item in items if item.kind is CalendarItemKind.CARD_STATEMENT]
    assert len({card.id for card in cards}) == 1
    assert len(await service.items(owner_id)) == 4


async def test_run_now_refuses_an_item_with_a_run_in_progress(pools: Pools) -> None:
    service, repository = _service(pools)
    owner_id = uuid4()
    item = await _weekly_research(repository, owner_id, datetime(2027, 1, 4, 12, tzinfo=UTC))
    launcher = HistoryLauncher([_run(item.id, datetime.now(UTC), RunStatus.RUNNING)])
    service.bind_launcher(launcher)

    with pytest.raises(CalendarItemStateError):
        await service.run_now(owner_id, item.id)

    assert launcher.launched == []


async def test_run_now_starts_an_item_whose_last_run_finished(pools: Pools) -> None:
    service, repository = _service(pools)
    owner_id = uuid4()
    item = await _weekly_research(repository, owner_id, datetime(2027, 1, 4, 12, tzinfo=UTC))
    launcher = HistoryLauncher([_run(item.id, datetime.now(UTC))])
    service.bind_launcher(launcher)

    await service.run_now(owner_id, item.id)

    assert [launched.id for launched in launcher.launched] == [item.id]


async def test_ready_orders_lists_only_payables_waiting_to_be_paid_in_belo(pools: Pools) -> None:
    service, repository = _service(pools)
    owner_id = uuid4()
    soon, later = date.today() + timedelta(days=5), date.today() + timedelta(days=9)

    async def bill(name: str, due: date) -> CalendarItem:
        return await repository.upsert(
            owner_id,
            CalendarItemDraft(
                kind=CalendarItemKind.BILL,
                title=f"Pagar {name}",
                payee=name,
                amount=Money(amount=Decimal(1000), currency=Currency.CLP),
                due_date=due,
                planned_date=date.today(),
                source="bill_intake",
                fingerprint=f"bill#{name}",
            ),
        )

    def order(item: CalendarItem) -> BeloOrder:
        assert item.amount is not None and item.due_date is not None
        return BeloOrder(
            payee=item.payee or "",
            amount=item.amount,
            reference=None,
            pay_by=item.due_date,
            console_url="https://belo.example/console",
            notes=[],
            prepared_by_run=uuid4(),
            prepared_at=datetime.now(UTC),
        )

    vtr, enel, scheduled, paid = (
        await bill("VTR", later),
        await bill("Enel", soon),
        await bill("Aguas", soon),
        await bill("Gas", soon),
    )
    for ready in (vtr, enel, paid):
        await service.store_order(owner_id, ready.id, order(ready))
    await service.mark_paid(owner_id, paid.id)
    await _weekly_research(repository, owner_id, datetime.now(UTC))

    ready = await service.ready_orders(owner_id)

    assert [item.title for item in ready] == ["Pagar Enel", "Pagar VTR"]
    assert scheduled.id not in {item.id for item in ready}
    assert await service.ready_orders(uuid4()) == []
