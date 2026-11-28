"""L2: measure signals from a window of normalized transactions. No detector raises."""

from datetime import date

from contracts.financial_memory import FinancialFact, MerchantProfile
from modules.financial_memory.normalize import pair_refunds
from modules.financial_memory.signals.anomalies import (
    acquisitions,
    amount_profiles,
    day_of_month_anchors,
    spend_anomalies,
)
from modules.financial_memory.signals.income import income_changes, income_events, windfalls
from modules.financial_memory.signals.life_events import detect_life_events
from modules.financial_memory.signals.recurrence import detect_drift, detect_recurrence
from modules.financial_memory.signals.traits import detect_traits
from modules.financial_memory.types import Signal, Txn


def detect_signals(
    txns: list[Txn],
    profiles: dict[str, MerchantProfile],
    facts: list[FinancialFact],
    today: date,
) -> list[Signal]:
    cancelled = pair_refunds(txns)
    recurrences = detect_recurrence(txns, cancelled, profiles)
    recurring_ids = {txn_id for signal in recurrences for txn_id in signal.transaction_ids}
    recurring_ids |= _explained_by_known_commitments(txns, facts)
    excluded = recurring_ids | cancelled
    profiles_by_category = amount_profiles(txns, cancelled)
    return [
        *recurrences,
        *detect_drift(txns, facts, today),
        *income_events(txns, excluded),
        *windfalls(txns, excluded),
        *income_changes(txns, facts),
        *acquisitions(txns, excluded, profiles),
        *profiles_by_category,
        *spend_anomalies(profiles_by_category),
        *day_of_month_anchors(txns, cancelled),
        *detect_traits(txns, cancelled, profiles, facts),
        *detect_life_events(txns, cancelled, recurrences, facts, profiles),
    ]


def _explained_by_known_commitments(txns: list[Txn], facts: list[FinancialFact]) -> set[str]:
    """Rows of a merchant whose commitment is stored. A retired one explains nothing."""
    subjects = {
        fact.subject_key
        for fact in facts
        if fact.status != "retired" and fact.structured.get("cadence")
    }
    return {txn.id for txn in txns if txn.merchant_key in subjects and not txn.is_own_transfer}
