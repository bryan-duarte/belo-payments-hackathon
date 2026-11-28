import calendar as month_calendar
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from contracts.financial_memory import Cadence

WEEKLY_HABIT_MAX_GAP_DAYS = 10
SUBSCRIPTION_LEAD_DAYS = 5
DEFAULT_FREQUENCY_DAYS = 30
MIN_FREQUENCY_DAYS = 7
MAX_FREQUENCY_DAYS = 30
RUN_HOUR = time(9, 0)
"""Runs start at 09:00 local time, not at midnight UTC."""
CADENCE_DAYS = {
    Cadence.WEEKLY: 7,
    Cadence.BIWEEKLY: 14,
    Cadence.MONTHLY: 30,
    Cadence.QUARTERLY: 91,
    Cadence.ANNUAL: 365,
}
CADENCE_MONTHS = {Cadence.MONTHLY: 1, Cadence.QUARTERLY: 3, Cadence.ANNUAL: 12}


def research_frequency_days(median_gap_days: float | None, cadence: Cadence | None) -> int:
    if cadence is Cadence.MONTHLY:
        return DEFAULT_FREQUENCY_DAYS
    if median_gap_days is not None and median_gap_days <= WEEKLY_HABIT_MAX_GAP_DAYS:
        return MIN_FREQUENCY_DAYS
    return DEFAULT_FREQUENCY_DAYS


def first_subscription_check(expected_charge: date, today: date) -> date:
    return max(today, expected_charge - timedelta(days=SUBSCRIPTION_LEAD_DAYS))


def planned_pay_date(due: date, today: date, salary_day: int | None, buffer_days: int) -> date:
    """Earliest day on or after payday that keeps `buffer_days` before the due date."""
    latest = due - timedelta(days=buffer_days)
    if latest <= today:
        return today
    if salary_day is None:
        return latest
    payday = _payday_on_or_before(latest, salary_day)
    return max(today, payday) if payday <= latest else latest


def _payday_on_or_before(limit: date, salary_day: int) -> date:
    year, month = limit.year, limit.month
    for _ in range(2):
        day = min(salary_day, month_calendar.monthrange(year, month)[1])
        if (candidate := date(year, month, day)) <= limit:
            return candidate
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return limit


def run_time(day: date, timezone: str) -> datetime:
    return datetime.combine(day, RUN_HOUR, tzinfo=ZoneInfo(timezone))


def local_today(timezone: str) -> date:
    return datetime.now(ZoneInfo(timezone)).date()


def next_charge(charge: date, cadence: Cadence) -> date:
    """Monthly charges keep their day of the month. Weekly charges step by days."""
    months = CADENCE_MONTHS.get(cadence)
    if months is None:
        return charge + timedelta(days=CADENCE_DAYS[cadence])
    index = charge.month - 1 + months
    year, month = charge.year + index // 12, index % 12 + 1
    return date(year, month, min(charge.day, month_calendar.monthrange(year, month)[1]))
