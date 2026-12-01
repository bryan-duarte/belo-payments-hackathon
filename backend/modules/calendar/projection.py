"""Items to dated entries: past runs, future research runs, charges, plans and dues."""

from collections import defaultdict
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from contracts.agent import RunView
from contracts.calendar import (
    PAYABLE_KINDS,
    CalendarEntry,
    CalendarItem,
    CalendarItemKind,
    CalendarItemStatus,
    CalendarMarker,
)
from contracts.financial_memory import Cadence
from modules.calendar.rules import next_charge

MAX_OCCURRENCES = 400
PROJECTED_STATUSES = (CalendarItemStatus.SCHEDULED, CalendarItemStatus.RUNNING)
PAY_DAY_STATUSES = (*PROJECTED_STATUSES, CalendarItemStatus.PAUSED)
"""A payable item shows its pay day only while the pay run is still ahead."""


def project(
    items: list[CalendarItem], runs: list[RunView], start: date, end: date, timezone: str
) -> list[CalendarEntry]:
    zone = ZoneInfo(timezone)
    runs_by_item: dict[UUID, list[tuple[UUID, datetime]]] = defaultdict(list)
    for run in runs:
        if run.calendar_item_id is not None:
            runs_by_item[run.calendar_item_id].append((run.id, run.created_at))
    entries = [
        entry
        for item in items
        for entry in _entries(item, _past_runs(item, runs_by_item), start, end, zone)
    ]
    return sorted(entries, key=lambda entry: (entry.on, entry.kind.value, entry.title))


def _past_runs(
    item: CalendarItem, runs_by_item: dict[UUID, list[tuple[UUID, datetime]]]
) -> list[tuple[UUID, datetime]]:
    """Every run of the item. Without the run history, only the last run that the item keeps."""
    if item.id in runs_by_item:
        return runs_by_item[item.id]
    if item.last_run_id is not None and item.last_run_at is not None:
        return [(item.last_run_id, item.last_run_at)]
    return []


def _entries(
    item: CalendarItem,
    past_runs: list[tuple[UUID, datetime]],
    start: date,
    end: date,
    zone: ZoneInfo,
) -> Iterator[CalendarEntry]:
    def entry(on: date, marker: CalendarMarker, run_id: UUID | None = None) -> CalendarEntry:
        return CalendarEntry(
            item_id=item.id,
            kind=item.kind,
            on=on,
            marker=marker,
            title=item.title,
            amount=item.amount,
            status=item.status,
            run_id=run_id,
            is_projection=run_id is None,
        )

    if item.kind not in PAYABLE_KINDS:
        for run_id, run_at in past_runs:
            ran_on = run_at.astimezone(zone).date()
            if start <= ran_on <= end:
                yield entry(ran_on, "run", run_id)
    if item.kind is CalendarItemKind.RESEARCH:
        if item.status is CalendarItemStatus.SCHEDULED and item.next_run_at and item.frequency_days:
            first = item.next_run_at.astimezone(zone).date()
            for on in _every(first, end, lambda day: day + timedelta(days=item.frequency_days)):
                if on >= start:
                    yield entry(on, "run")
    elif item.kind is CalendarItemKind.SUBSCRIPTION:
        if item.due_date and item.status in PROJECTED_STATUSES:
            cadence = Cadence(str(item.details.get("cadence", Cadence.MONTHLY.value)))
            for on in _every(item.due_date, end, lambda day: next_charge(day, cadence)):
                if on >= start:
                    yield entry(on, "charge")
    elif item.kind is CalendarItemKind.OFFER:
        if item.due_date and start <= item.due_date <= end:
            yield entry(item.due_date, "offer")
    else:
        # One payable is one bill: its pay run is the pay day, not a third entry, and once the
        # order is ready, paid or failed, only the due date is left.
        # A card statement is only a reminder: Belo cannot pay it, so it has no pay day.
        is_pay_day_ahead = (
            item.kind is CalendarItemKind.BILL
            and item.status in PAY_DAY_STATUSES
            and item.planned_date != item.due_date
        )
        if is_pay_day_ahead and item.planned_date and start <= item.planned_date <= end:
            yield entry(item.planned_date, "planned")
        if item.due_date and start <= item.due_date <= end:
            yield entry(item.due_date, "due")


def _every(first: date, end: date, step) -> Iterator[date]:
    day = first
    for _ in range(MAX_OCCURRENCES):
        if day > end:
            return
        yield day
        day = step(day)
