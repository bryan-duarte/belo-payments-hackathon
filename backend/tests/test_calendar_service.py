from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from clients.financial_memory import FinancialMemoryClient
from clients.statements import StatementsClient
from contracts.agent import RunPurpose, RunStatus, RunView
from contracts.calendar import (
    CalendarItem,
    CalendarItemDraft,
    CalendarItemKind,
    CalendarItemStatus,
    CalendarItemUpdate,
    Offer,
)
from core.config import CalendarSettings
from core.db import Pools
from modules.calendar import (
    CalendarDependencies,
    CalendarItemNotFoundError,
    CalendarItemStateError,
    CalendarRepository,
    CalendarService,
)
from tests.test_calendar_planner import profile, statement

SETTINGS = CalendarSettings(timezone="America/Santiago")


class FakeFinancialMemory:
    async def profile(self, owner_id: UUID):
        return profile()

    async def facts(self, owner_id: UUID):
        return profile().facts


class FakeStatements:
    def __init__(self) -> None:
        due = date.today() + timedelta(days=15)
        self.statements = [statement().model_copy(update={"due_date": due})]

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


def _service(pools: Pools) -> tuple[CalendarService, CalendarRepository]:
    repository = CalendarRepository(pools.product.sessionmaker)
    service = CalendarService(
        CalendarDependencies(
            repository=repository,
            financial_memory=FinancialMemoryClient(FakeFinancialMemory()),  # type: ignore[arg-type]
            statements=StatementsClient(FakeStatements()),  # type: ignore[arg-type]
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


def _run(item_id: UUID, created_at: datetime) -> RunView:
    return RunView(
        id=uuid4(),
        instruction="Find promos",
        status=RunStatus.COMPLETED,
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
