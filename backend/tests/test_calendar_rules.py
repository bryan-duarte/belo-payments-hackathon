from datetime import date

from contracts.financial_memory import Cadence
from modules.calendar.rules import next_charge, planned_pay_date, research_frequency_days

TODAY = date(2026, 11, 20)


def test_planned_pay_date_waits_for_payday() -> None:
    assert planned_pay_date(date(2026, 12, 5), TODAY, 25, 2) == date(2026, 11, 25)


def test_planned_pay_date_without_salary_keeps_the_buffer() -> None:
    assert planned_pay_date(date(2026, 12, 5), TODAY, None, 2) == date(2026, 12, 3)


def test_planned_pay_date_close_to_due_is_today() -> None:
    assert planned_pay_date(date(2026, 11, 21), TODAY, 25, 2) == TODAY


def test_research_frequency() -> None:
    assert research_frequency_days(5, None) == 7
    assert research_frequency_days(20, None) == 30
    assert research_frequency_days(5, Cadence.MONTHLY) == 30


def test_next_charge_keeps_the_day_and_clamps_the_month_end() -> None:
    assert next_charge(date(2026, 1, 31), Cadence.MONTHLY) == date(2026, 2, 28)
    assert next_charge(date(2026, 1, 3), Cadence.WEEKLY) == date(2026, 1, 10)
