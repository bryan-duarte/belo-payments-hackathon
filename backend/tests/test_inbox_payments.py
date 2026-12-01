from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from contracts.agent import RunPurpose, RunStatus, RunView
from contracts.calendar import BeloOrder, CalendarItem, CalendarItemStatus
from contracts.inbox import PaymentStatus
from contracts.money import Currency, Money
from contracts.payments import OperationRecord, OperationStatus, PaymentRequest
from modules.inbox.service import _run_item

AMOUNT = Money(amount=Decimal(38_000), currency=Currency.CLP)


def _run(purpose: RunPurpose, calendar_item: bool = True) -> RunView:
    return RunView(
        id=uuid4(),
        instruction="Llegó la boleta de Lucía Morales...",
        title="Pagar Lucía Morales",
        status=RunStatus.COMPLETED,
        summary="Pagué la boleta.",
        limit_hit=None,
        operation_id=uuid4(),
        created_at=datetime.now(UTC),
        purpose=purpose,
        calendar_item_id=uuid4() if calendar_item else None,
    )


def _operation(status: OperationStatus) -> OperationRecord:
    return OperationRecord.model_construct(
        status=status, request=PaymentRequest.model_construct(amount=AMOUNT)
    )


def _item(status: CalendarItemStatus, run: RunView) -> CalendarItem:
    order = BeloOrder.model_construct(prepared_by_run=run.id, amount=AMOUNT)
    return CalendarItem.model_construct(status=status, order=order, amount=AMOUNT)


@pytest.mark.parametrize(
    ("status", "payment", "needs_you"),
    [
        (OperationStatus.EXECUTED, PaymentStatus.PAID, False),
        (OperationStatus.BLOCKED, PaymentStatus.BLOCKED, False),
        (OperationStatus.REJECTED, PaymentStatus.BLOCKED, False),
        (OperationStatus.EXECUTING, PaymentStatus.TO_PAY, True),
    ],
)
def test_a_run_shows_where_its_belo_payment_stands(
    status: OperationStatus, payment: PaymentStatus, needs_you: bool
) -> None:
    item = _run_item(_run(RunPurpose.CHAT), _operation(status), None)

    assert (item.payment, item.needs_you, item.amount) == (payment, needs_you, AMOUNT)
    assert item.title == "Pagar Lucía Morales"
    assert item.scheduled


def test_a_belo_order_ready_to_pay_needs_you_until_it_is_paid() -> None:
    run = _run(RunPurpose.BILL_ORDER)

    ready = _run_item(run, None, _item(CalendarItemStatus.AWAITING_PAYMENT, run))
    paid = _run_item(run, None, _item(CalendarItemStatus.PAID, run))

    assert (ready.payment, ready.needs_you) == (PaymentStatus.TO_PAY, True)
    assert (paid.payment, paid.needs_you) == (PaymentStatus.PAID, False)


def test_a_run_without_a_payment_is_not_a_payment() -> None:
    run = _run(RunPurpose.RESEARCH, calendar_item=False).model_copy(update={"operation_id": None})

    item = _run_item(run, None, None)

    assert (item.payment, item.amount, item.needs_you, item.scheduled) == (
        None,
        None,
        False,
        False,
    )
    assert item.purpose is RunPurpose.RESEARCH
