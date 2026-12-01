from datetime import date, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field

from contracts._base import ApiModel, StrictModel
from contracts.money import Money


class CalendarItemKind(StrEnum):
    RESEARCH = "research"
    BILL = "bill"
    CARD_STATEMENT = "card_statement"
    SUBSCRIPTION = "subscription"
    OFFER = "offer"


class CalendarItemStatus(StrEnum):
    SCHEDULED = "scheduled"
    RUNNING = "running"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    DONE = "done"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    FAILED = "failed"
    BLOCKED = "blocked"


RUNNABLE_KINDS = frozenset(
    {CalendarItemKind.RESEARCH, CalendarItemKind.BILL, CalendarItemKind.CARD_STATEMENT}
)
PAYABLE_KINDS = frozenset({CalendarItemKind.BILL, CalendarItemKind.CARD_STATEMENT})


class BeloOrder(StrictModel):
    """Stored on the item and shown as the order card."""

    payee: str
    amount: Money
    reference: str | None
    pay_by: date
    console_url: str
    notes: list[str]
    prepared_by_run: UUID
    prepared_at: datetime


class Offer(StrictModel):
    """One finding of a research run."""

    title: str
    source_url: str
    requires: str | None
    discount: str | None
    valid_on: date | None
    valid_until: date | None


class CalendarItemDraft(StrictModel):
    """What the planner, the bill intake or a research run wants on the calendar."""

    kind: CalendarItemKind
    title: str
    subject_key: str | None = None
    payee: str | None = None
    amount: Money | None = None
    due_date: date | None = None
    planned_date: date | None = None
    next_run_at: datetime | None = None
    frequency_days: int | None = None
    source: str
    source_ref: str | None = None
    fingerprint: str
    details: dict[str, object] = Field(default_factory=dict)


class CalendarItem(ApiModel):
    id: UUID
    owner_id: UUID
    kind: CalendarItemKind
    status: CalendarItemStatus
    title: str
    subject_key: str | None
    payee: str | None
    amount: Money | None
    due_date: date | None
    planned_date: date | None
    next_run_at: datetime | None
    frequency_days: int | None
    last_run_id: UUID | None
    last_run_at: datetime | None
    source: str
    source_ref: str | None
    fingerprint: str
    details: dict[str, object]
    order: BeloOrder | None
    user_edited: bool
    created_at: datetime
    updated_at: datetime


CalendarMarker = Literal["run", "planned", "due", "charge", "offer"]


class CalendarEntry(ApiModel):
    item_id: UUID
    kind: CalendarItemKind
    on: date
    marker: CalendarMarker
    title: str
    amount: Money | None
    status: CalendarItemStatus
    run_id: UUID | None
    is_projection: bool


class CalendarWindow(ApiModel):
    start: date
    end: date
    entries: list[CalendarEntry]


class CalendarItemUpdate(ApiModel):
    frequency_days: int | None = Field(default=None, ge=7, le=90)
    planned_date: date | None = None
    paused: bool | None = None


class BillDraft(StrictModel):
    """From the bill intake."""

    payee: str
    amount: Money
    due_date: date
    reference: str | None
    source_ref: str
    fingerprint: str
    details: dict[str, object]
