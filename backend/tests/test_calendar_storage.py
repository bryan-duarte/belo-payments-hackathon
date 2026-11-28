from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from contracts.calendar import CalendarItemDraft, CalendarItemKind
from contracts.money import Currency, Money
from core.db import Pools
from modules.calendar.repository import CalendarRepository


def _research(frequency_days: int = 7) -> CalendarItemDraft:
    return CalendarItemDraft(
        kind=CalendarItemKind.RESEARCH,
        title="Promos at McDonald's",
        subject_key="mcdonalds",
        next_run_at=datetime.now(UTC) - timedelta(minutes=1),
        frequency_days=frequency_days,
        source="planner",
        fingerprint="research#mcdonalds",
        details={"query": {"merchant": "McDonald's"}},
    )


async def test_a_replan_keeps_the_frequency_that_the_user_changed(pools: Pools) -> None:
    repository = CalendarRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    item = await repository.upsert(owner_id, _research())
    await repository.change(owner_id, item.id, frequency_days=14, user_edited=True)
    replanned = await repository.upsert(owner_id, _research(frequency_days=7))
    assert replanned.id == item.id
    assert replanned.frequency_days == 14


async def test_two_claims_never_take_the_same_row(pools: Pools) -> None:
    repository = CalendarRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    item = await repository.upsert(owner_id, _research())
    first = await repository.claim_due(10, timedelta(minutes=10))
    second = await repository.claim_due(10, timedelta(minutes=10))
    assert item.id in {claimed.id for claimed in first}
    assert item.id not in {claimed.id for claimed in second}


async def test_a_bill_amount_round_trips(pools: Pools) -> None:
    repository = CalendarRepository(pools.product.sessionmaker)
    draft = CalendarItemDraft(
        kind=CalendarItemKind.CARD_STATEMENT,
        title="Pay the BCI card",
        amount=Money(amount=Decimal("350000"), currency=Currency.CLP),
        due_date=date(2026, 12, 5),
        source="planner",
        fingerprint=f"card_statement#{uuid4()}",
    )
    item = await repository.upsert(uuid4(), draft)
    assert item.amount == draft.amount
