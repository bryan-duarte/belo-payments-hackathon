"""Notable credits: income events, windfalls and income changes.

The salary itself is a credit recurrence (see `recurrence`). Credits that a recurrence
explains are never notable again here.
"""

from collections import defaultdict
from statistics import median

from contracts.financial_memory import Certainty, FactStatus, FinancialFact
from modules.financial_memory.signals.stats import life_signal, money_floor, predicate_key
from modules.financial_memory.types import (
    SIG_INCOME_EVENT,
    SIG_LIFE_INCOME_CHANGE,
    SIG_LIFE_WINDFALL,
    Signal,
    Txn,
)

INCOME_FLOOR_USD = 100.0
WINDFALL_FLOOR_USD = 500.0
NOTABLE_CREDIT_MULTIPLE = 3
WINDFALL_MULTIPLE = 2.5
INCOME_CHANGE_SHARE = 0.15
MIN_OBSERVATIONS_FOR_CHANGE = 2


def _credits(txns: list[Txn], excluded: set[str]) -> list[Txn]:
    return [
        txn
        for txn in txns
        if not txn.is_debit and not txn.is_own_transfer and txn.id not in excluded
    ]


def income_events(txns: list[Txn], recurring_ids: set[str]) -> list[Signal]:
    """A credit 3x the median credit. With no baseline, any credit above the floor."""
    credits = _credits(txns, recurring_ids)
    if not credits:
        return []
    median_credit = float(median(txn.amount for txn in credits))
    has_baseline = len(credits) >= 2
    signals = []
    for credit in credits:
        if has_baseline:
            notable, confidence = credit.amount >= NOTABLE_CREDIT_MULTIPLE * median_credit, 0.65
        else:
            notable = credit.amount >= money_floor(INCOME_FLOOR_USD, credit.currency)
            confidence = 0.5
        if not notable:
            continue
        signals.append(
            life_signal(
                SIG_INCOME_EVENT,
                credit.merchant_key,
                credit.brand_display,
                {
                    "amount": credit.amount,
                    "currency": credit.currency,
                    "median_credit": round(median_credit, 2) if has_baseline else None,
                },
                [credit],
                confidence,
                Certainty.CONFIRMED,
                "money",
                credit.posted_at,
                extra_hash=(credit.id,),
            )
        )
    return signals


def windfalls(txns: list[Txn], recurring_ids: set[str]) -> list[Signal]:
    """A large irregular deposit: a bonus shape, or a material credit from a new payer."""
    candidates = [
        txn
        for txn in _credits(txns, recurring_ids)
        if txn.amount >= money_floor(WINDFALL_FLOOR_USD, txn.currency)
    ]
    regular = [txn for txn in txns if not txn.is_debit and txn.id in recurring_ids]
    baseline = regular or [txn for txn in txns if not txn.is_debit and not txn.is_own_transfer]
    median_credit = float(median(txn.amount for txn in baseline)) if baseline else 0.0
    regular_payers = {txn.merchant_key for txn in regular}
    signals = []
    for credit in candidates:
        is_bonus = bool(median_credit) and credit.amount >= WINDFALL_MULTIPLE * median_credit
        is_outside_source = bool(regular_payers) and credit.merchant_key not in regular_payers
        if not (is_bonus or is_outside_source):
            continue
        signals.append(
            life_signal(
                SIG_LIFE_WINDFALL,
                predicate_key("windfall", credit.merchant_key, credit.id),
                credit.brand_display,
                {
                    "amount": credit.amount,
                    "median_credit": round(median_credit, 2),
                    "shape": "bonus" if is_bonus else "outside_source",
                    "currency": credit.currency,
                },
                [credit],
                0.65 if is_bonus else 0.55,
                Certainty.POSSIBLE,
                "money",
                credit.posted_at,
            )
        )
    return signals


def income_changes(txns: list[Txn], facts: list[FinancialFact]) -> list[Signal]:
    """The median credit of a known income source moved 15% or more from the stored amount."""
    by_payer: dict[str, list[Txn]] = defaultdict(list)
    for txn in _credits(txns, set()):
        by_payer[txn.merchant_key].append(txn)
    signals = []
    for fact in facts:
        prior = float(fact.structured.get("amount_median") or 0.0)  # type: ignore[arg-type]
        members = by_payer.get(fact.subject_key, [])
        if (
            fact.status is FactStatus.RETIRED
            or fact.structured.get("direction") != "credit"
            or prior <= 0
            or len(members) < MIN_OBSERVATIONS_FOR_CHANGE
        ):
            continue
        new_amount = float(median(txn.amount for txn in members))
        change = (new_amount - prior) / prior
        if abs(change) < INCOME_CHANGE_SHARE:
            continue
        signals.append(
            life_signal(
                SIG_LIFE_INCOME_CHANGE,
                predicate_key("income_change", fact.subject_key, members[-1].posted_at),
                fact.subject_display,
                {
                    "direction_of_change": "increase" if change > 0 else "decrease",
                    "prior_amount": round(prior, 2),
                    "new_amount": round(new_amount, 2),
                    "change_share": round(change, 4),
                    "currency": members[-1].currency,
                },
                members,
                0.65,
                Certainty.POSSIBLE,
                "work",
                members[-1].posted_at,
            )
        )
    return signals
