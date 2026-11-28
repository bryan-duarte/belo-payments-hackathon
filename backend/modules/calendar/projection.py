"""Items to dated entries: the last run, future research runs, charges, plans and dues."""

from collections.abc import Iterator
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from contracts.calendar import (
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


def project(
    items: list[CalendarItem], start: date, end: date, timezone: str
) -> list[CalendarEntry]:
    zone = ZoneInfo(timezone)
    entries = [entry for item in items for entry in _entries(item, start, end, zone)]
    return sorted(entries, key=lambda entry: (entry.on, entry.kind.value, entry.title))


def _entries(item: CalendarItem, start: date, end: date, zone: ZoneInfo) -> Iterator[CalendarEntry]:
    def entry(on: date, marker: CalendarMarker, projected: bool = True) -> CalendarEntry:
        return CalendarEntry(
            item_id=item.id,
            kind=item.kind,
            on=on,
            marker=marker,
            title=item.title,
            amount=item.amount,
            status=item.status,
            run_id=None if projected else item.last_run_id,
            is_projection=projected,
        )

    if item.last_run_at is not None and start <= item.last_run_at.astimezone(zone).date() <= end:
        yield entry(item.last_run_at.astimezone(zone).date(), "run", projected=False)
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
        if item.planned_date and start <= item.planned_date <= end:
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
