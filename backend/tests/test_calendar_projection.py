from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from contracts.agent import RunPurpose, RunStatus, RunView
from contracts.calendar import CalendarItem, CalendarItemKind, CalendarItemStatus
from contracts.money import Currency, Money
from modules.calendar.projection import project

TIMEZONE = "America/Santiago"
TODAY = date(2026, 12, 1)
DUE = date(2026, 12, 11)
WINDOW = (date(2026, 11, 30), date(2027, 1, 3))


def _bill(status: CalendarItemStatus, planned: date = TODAY) -> CalendarItem:
    ran_at = datetime(2026, 12, 1, 12, tzinfo=UTC)
    now = datetime.now(UTC)
    return CalendarItem(
        id=uuid4(),
        owner_id=uuid4(),
        kind=CalendarItemKind.BILL,
        status=status,
        title="Pagar Enel",
        subject_key=None,
        payee="Enel",
        amount=Money(amount=Decimal(52870), currency=Currency.CLP),
        due_date=DUE,
        planned_date=planned,
        next_run_at=None,
        frequency_days=None,
        last_run_id=uuid4(),
        last_run_at=ran_at,
        source="bill_intake",
        source_ref=None,
        fingerprint=f"bill#{uuid4()}",
        details={},
        order=None,
        user_edited=False,
        created_at=now,
        updated_at=now,
    )


def _run_of(item: CalendarItem) -> RunView:
    return RunView(
        id=item.last_run_id or uuid4(),
        instruction="Prepara la orden",
        status=RunStatus.COMPLETED,
        summary=None,
        limit_hit=None,
        operation_id=None,
        created_at=item.last_run_at or datetime.now(UTC),
        purpose=RunPurpose.BILL_ORDER,
        calendar_item_id=item.id,
    )


@pytest.mark.parametrize(
    "status",
    [
        CalendarItemStatus.AWAITING_PAYMENT,
        CalendarItemStatus.FAILED,
        CalendarItemStatus.PAID,
    ],
)
def test_a_payable_after_its_pay_run_is_one_entry_on_its_due_date(
    status: CalendarItemStatus,
) -> None:
    bill = _bill(status)
    entries = project([bill], [_run_of(bill)], *WINDOW, TIMEZONE)
    assert [(entry.on, entry.marker) for entry in entries] == [(DUE, "due")]


def test_a_scheduled_payable_shows_its_pay_day_and_its_due_date() -> None:
    bill = _bill(CalendarItemStatus.SCHEDULED, planned=DUE - timedelta(days=3))
    bill = bill.model_copy(update={"last_run_id": None, "last_run_at": None})
    entries = project([bill], [], *WINDOW, TIMEZONE)
    assert [(entry.on, entry.marker) for entry in entries] == [
        (DUE - timedelta(days=3), "planned"),
        (DUE, "due"),
    ]


def test_a_pay_day_on_the_due_date_is_one_entry() -> None:
    bill = _bill(CalendarItemStatus.SCHEDULED, planned=DUE)
    entries = project([bill], [], *WINDOW, TIMEZONE)
    assert [(entry.on, entry.marker) for entry in entries] == [(DUE, "due")]
