"""Recurring flows and the drift of the commitments already stored."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from statistics import median
from typing import NamedTuple

from contracts.financial_memory import Cadence, FactStatus, FinancialFact, MerchantProfile
from modules.financial_memory.normalize import UNRESOLVED
from modules.financial_memory.signals.stats import day_gaps, mad, make_signal
from modules.financial_memory.types import (
    DIM_COMMITMENT,
    DIM_INCOME_PROFILE,
    SIG_COMMITMENT_DRIFT,
    SIG_RECURRENCE,
    Signal,
    Txn,
)


class CadenceBand(NamedTuple):
    cadence: Cadence
    min_gap_days: int
    max_gap_days: int
    min_occurrences: int
    min_span_days: int


CADENCE_BANDS = (
    CadenceBand(Cadence.WEEKLY, 6, 8, 6, 35),
    CadenceBand(Cadence.BIWEEKLY, 13, 16, 4, 42),
    CadenceBand(Cadence.MONTHLY, 27, 33, 3, 60),
    CadenceBand(Cadence.QUARTERLY, 85, 95, 3, 170),
    CadenceBand(Cadence.ANNUAL, 355, 375, 2, 350),
)
MIN_OCCURRENCES = 3
MIN_REGULARITY = 0.75
BASE_CONFIDENCE = 0.35
PER_EXTRA_OCCURRENCE = 0.12
MAX_EXTRA_OCCURRENCES = 4
REGULARITY_WEIGHT = 0.25
STABILITY_WEIGHT = 0.10
FIXED_AMOUNT_STABILITY = 0.95
MIN_TOLERANCE_DAYS = 3
TOLERANCE_SHARE = 0.25
DEFAULT_DRIFT_TOLERANCE_DAYS = 7
DRIFT_CONFIRM_CONFIDENCE = 0.8
DRIFT_MISS_CONFIDENCE = 0.65
DRIFTING_STATUSES = (FactStatus.ACTIVE, FactStatus.WEAKENING)
CALENDAR_MONTHS = {Cadence.MONTHLY: 1, Cadence.QUARTERLY: 3, Cadence.ANNUAL: 12}


def excluded_from_flows(txn: Txn) -> bool:
    """Own-account movement is not income and not a commitment."""
    return txn.is_own_transfer or txn.merchant_key == UNRESOLVED


def detect_recurrence(
    txns: list[Txn], cancelled: set[str], profiles: dict[str, MerchantProfile]
) -> list[Signal]:
    """One signal per (merchant, direction, currency) that repeats on a cadence band.

    A debit must be merchant spend: a transfer or an ATM withdrawal is no commitment. A credit
    is not gated, because "not merchant spend" is exactly what a salary is.
    """
    groups: dict[tuple[str, str, str], list[Txn]] = defaultdict(list)
    for txn in txns:
        if txn.id in cancelled or excluded_from_flows(txn):
            continue
        profile = profiles.get(txn.merchant_key)
        if txn.is_debit and profile is not None and not profile.is_merchant_spend:
            continue
        groups[(txn.merchant_key, txn.direction, txn.currency)].append(txn)
    signals = [_recurrence(group, profiles) for group in groups.values()]
    return [signal for signal in signals if signal is not None]


def _band(median_gap: float, occurrences: int, span_days: int) -> CadenceBand | None:
    for band in CADENCE_BANDS:
        if band.min_gap_days <= median_gap <= band.max_gap_days:
            enough = occurrences >= band.min_occurrences and span_days >= band.min_span_days
            return band if enough else None
    return None


def _recurrence(group: list[Txn], profiles: dict[str, MerchantProfile]) -> Signal | None:
    if len(group) < MIN_OCCURRENCES:
        return None
    group = sorted(group, key=lambda txn: txn.posted_at)
    gaps = day_gaps([txn.posted_at for txn in group])
    median_gap = float(median(gaps))
    if median_gap <= 0:
        return None
    regularity = 1.0 - min(1.0, mad(gaps, median_gap) / median_gap)
    if regularity < MIN_REGULARITY:
        return None
    first, last = group[0], group[-1]
    band = _band(median_gap, len(group), (last.posted_at - first.posted_at).days)
    if band is None:
        return None
    amounts = [txn.amount for txn in group]
    amount_median = float(median(amounts))
    stability = 1.0 - min(1.0, mad(amounts, amount_median) / amount_median)
    profile = profiles.get(last.merchant_key)
    confidence = (
        BASE_CONFIDENCE
        + PER_EXTRA_OCCURRENCE * min(len(group) - band.min_occurrences, MAX_EXTRA_OCCURRENCES)
        + REGULARITY_WEIGHT * regularity
        + STABILITY_WEIGHT * stability
    )
    measurement: dict[str, object] = {
        "cadence": band.cadence.value,
        "commitment_kind": profile.commitment_kind.value if profile and last.is_debit else None,
        "spend_category": profile.spend_category if profile else None,
        "gap_days_median": median_gap,
        "regularity": round(regularity, 4),
        "amount_median": round(amount_median, 2),
        "amount_stability": round(stability, 4),
        "kind": "fixed" if stability >= FIXED_AMOUNT_STABILITY else "variable",
        "currency": last.currency,
        "direction": last.direction,
        "occurrences": len(group),
        "first_seen": first.posted_at.isoformat(),
        "last_seen": last.posted_at.isoformat(),
        "expected_next": next_occurrence(last.posted_at, band.cadence, median_gap).isoformat(),
        "tolerance_days": max(MIN_TOLERANCE_DAYS, round(TOLERANCE_SHARE * median_gap)),
        "bank_slug": last.bank_slug,
        "card_last4": last.card_last4,
    }
    return make_signal(
        SIG_RECURRENCE,
        last.merchant_key,
        last.brand_display,
        measurement,
        group,
        confidence,
        dimension=DIM_COMMITMENT if last.is_debit else DIM_INCOME_PROFILE,
        extra_hash=(last.currency, last.direction),
    )


def next_occurrence(anchor: date, cadence: Cadence, gap_days: float, cycles: int = 1) -> date:
    """Monthly flows keep their day of the month. Weekly flows step by the measured gap."""
    months = CALENDAR_MONTHS.get(cadence)
    if months is None:
        return anchor + timedelta(days=round(gap_days) * cycles)
    month_index = anchor.month - 1 + months * cycles
    year, month = anchor.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(anchor.day, monthrange(year, month)[1]))


def detect_drift(txns: list[Txn], facts: list[FinancialFact], today: date) -> list[Signal]:
    """Diff each active commitment against the window: a confirm or a miss.

    Only charges inside the current cycle confirm it. Any charge in the window would revive a
    cancelled subscription on every full-window run.
    """
    by_flow: dict[tuple[str, str], list[Txn]] = defaultdict(list)
    for txn in txns:
        if not excluded_from_flows(txn):
            by_flow[(txn.merchant_key, txn.direction)].append(txn)
    signals: list[Signal] = []
    for fact in facts:
        structured = fact.structured
        cadence, direction = structured.get("cadence"), structured.get("direction")
        if fact.status not in DRIFTING_STATUSES or not cadence or not direction:
            continue
        expected_next = _date(structured.get("expected_next"))
        tolerance = int(structured.get("tolerance_days") or DEFAULT_DRIFT_TOLERANCE_DAYS)
        prior_misses = int(fact.support.get("consecutive_misses") or 0)
        window = by_flow.get((fact.subject_key, str(direction)), [])
        cycle_opens = expected_next - timedelta(days=tolerance) if expected_next else None
        matched = [txn for txn in window if cycle_opens is None or txn.posted_at >= cycle_opens]
        base = {"cadence": cadence, "direction": direction, "prior_misses": prior_misses}
        if matched:
            signals.append(
                make_signal(
                    SIG_COMMITMENT_DRIFT,
                    fact.subject_key,
                    fact.subject_display,
                    {
                        **base,
                        "kind": "confirm",
                        "amount_median": structured.get("amount_median"),
                        "currency": structured.get("currency"),
                        "matched_amounts": [txn.amount for txn in matched],
                        "occurred_at": max(txn.posted_at for txn in matched).isoformat(),
                    },
                    matched,
                    DRIFT_CONFIRM_CONFIDENCE,
                    extra_hash=(str(direction), "confirm"),
                )
            )
        elif expected_next and today > expected_next + timedelta(days=tolerance):
            signals.append(
                make_signal(
                    SIG_COMMITMENT_DRIFT,
                    fact.subject_key,
                    fact.subject_display,
                    {
                        **base,
                        "kind": "miss",
                        "consecutive_misses": prior_misses + 1,
                        "expected_next": expected_next.isoformat(),
                    },
                    [],
                    DRIFT_MISS_CONFIDENCE,
                    extra_hash=(str(direction), "miss"),
                )
            )
    return signals


def _date(raw: object) -> date | None:
    return date.fromisoformat(raw) if isinstance(raw, str) and raw else None
