"""Life events: what changed in the user's life.

Domain membership comes from the classifier. These detectors own the temporal reasoning.
A cluster proves that money moved and only suggests the event, so it is `possible`.
"""

from collections import defaultdict
from datetime import date
from statistics import median
from typing import NamedTuple

from contracts.financial_memory import Certainty, FactStatus, FinancialFact, MerchantProfile
from modules.financial_memory.signals.stats import life_signal, money_floor, predicate_key
from modules.financial_memory.types import (
    SIG_LIFE_FINANCIAL_STRESS,
    SIG_LIFE_GIFT_SPIKE,
    SIG_LIFE_HOUSING_COST_CHANGE,
    SIG_LIFE_INVESTMENT_START,
    SIG_LIFE_MEDICAL_CLUSTER,
    SIG_LIFE_NEW_COMMITMENT,
    SIG_LIFE_NEW_DEBT,
    SIG_LIFE_RELOCATION,
    SIG_LIFE_TRAVEL_CLUSTER,
    SIG_LIFE_WEDDING_PLANNING,
    SIG_LIFE_WELLNESS_START,
    Signal,
    Txn,
)

CLUSTER_WINDOW_DAYS = 21
MIN_CLUSTER_MERCHANTS = 2
MAX_LISTED_MERCHANTS = 6
NEW_COMMITMENT_MIN_LEAD_DAYS = 10
"""Days of quiet before the first charge. Without it a long-running charge looks new."""
HOUSING_CHANGE_SHARE = 0.08
STRESS_DROP_SHARE = 0.35
MIN_DISCRETIONARY = 8
MIN_DISCRETIONARY_BEFORE = 4
MIN_DISCRETIONARY_AFTER = 2
DEBT_FLOOR_USD = 100.0
INVESTMENT_FLOOR_USD = 100.0


class ClusterPlan(NamedTuple):
    domain: str
    signal_type: str
    life_domain: str
    display: str


class CommitmentPlan(NamedTuple):
    domain: str
    signal_type: str
    life_domain: str
    label: str
    floor_usd: float


CLUSTER_PLANS = (
    ClusterPlan("medical", SIG_LIFE_MEDICAL_CLUSTER, "health", "Health-related spending"),
    ClusterPlan("moving", SIG_LIFE_RELOCATION, "home", "Moving-related spending"),
    ClusterPlan("wedding", SIG_LIFE_WEDDING_PLANNING, "social", "Wedding-related spending"),
    ClusterPlan("travel", SIG_LIFE_TRAVEL_CLUSTER, "travel", "Travel-related spending"),
    ClusterPlan("gifting", SIG_LIFE_GIFT_SPIKE, "social", "Gift-related spending"),
)
COMMITMENT_PLANS = (
    CommitmentPlan("childcare", SIG_LIFE_NEW_COMMITMENT, "home", "childcare or schooling", 0.0),
    CommitmentPlan("insurance", SIG_LIFE_NEW_COMMITMENT, "money", "insurance", 0.0),
    CommitmentPlan("wellness", SIG_LIFE_WELLNESS_START, "health", "fitness or wellness", 0.0),
    CommitmentPlan("lending", SIG_LIFE_NEW_DEBT, "money", "a loan or credit", DEBT_FLOOR_USD),
    CommitmentPlan(
        "investment", SIG_LIFE_INVESTMENT_START, "money", "investing", INVESTMENT_FLOOR_USD
    ),
)


def _in_domain(profiles: dict[str, MerchantProfile], txn: Txn, domain: str) -> bool:
    profile = profiles.get(txn.merchant_key)
    return profile is not None and profile.in_domain(domain)


def _spend(txns: list[Txn], cancelled: set[str]) -> list[Txn]:
    return [
        txn for txn in txns if txn.is_debit and not txn.is_own_transfer and txn.id not in cancelled
    ]


def _clusters(txns: list[Txn]) -> list[list[Txn]]:
    """Greedy: consecutive rows within 21 days of the first row of the cluster."""
    clusters: list[list[Txn]] = []
    for txn in sorted(txns, key=lambda item: item.posted_at):
        if clusters and (txn.posted_at - clusters[-1][0].posted_at).days <= CLUSTER_WINDOW_DAYS:
            clusters[-1].append(txn)
        else:
            clusters.append([txn])
    return clusters


def domain_clusters(spend: list[Txn], profiles: dict[str, MerchantProfile]) -> list[Signal]:
    """Two or more distinct merchants of one domain within 21 days. One pharmacy is a purchase."""
    signals = []
    for plan in CLUSTER_PLANS:
        members = [txn for txn in spend if _in_domain(profiles, txn, plan.domain)]
        for cluster in _clusters(members):
            merchants = {txn.merchant_key for txn in cluster}
            if len(merchants) < MIN_CLUSTER_MERCHANTS:
                continue
            first, last = cluster[0].posted_at, cluster[-1].posted_at
            signals.append(
                life_signal(
                    plan.signal_type,
                    predicate_key(plan.domain, "cluster", first.isoformat()),
                    plan.display,
                    {
                        "domain": plan.domain,
                        "merchant_count": len(merchants),
                        "merchants": sorted({txn.brand_display for txn in cluster})[
                            :MAX_LISTED_MERCHANTS
                        ],
                        "transaction_count": len(cluster),
                        "amount_total": round(sum(txn.amount for txn in cluster), 2),
                        "window_start": first.isoformat(),
                        "window_end": last.isoformat(),
                        "currency": cluster[0].currency,
                    },
                    cluster,
                    min(0.8, 0.4 + 0.1 * len(merchants)),
                    Certainty.POSSIBLE,
                    plan.life_domain,
                    last,
                )
            )
    return signals


def new_commitments(
    recurrences: list[Signal],
    facts: list[FinancialFact],
    window_start: date | None,
    profiles: dict[str, MerchantProfile],
) -> list[Signal]:
    """A recurring debit the memory does not know, that began after a quiet lead period."""
    known = {fact.subject_key for fact in facts}
    signals = []
    for recurrence in recurrences:
        measurement = recurrence.measurement
        first_seen = date.fromisoformat(str(measurement["first_seen"]))
        began_in_window = (
            window_start is not None
            and (first_seen - window_start).days >= NEW_COMMITMENT_MIN_LEAD_DAYS
        )
        profile = profiles.get(recurrence.subject_key)
        if (
            measurement.get("direction") != "debit"
            or recurrence.subject_key in known
            or not began_in_window
            or profile is None
        ):
            continue
        currency = str(measurement["currency"])
        for plan in COMMITMENT_PLANS:
            amount = float(measurement["amount_median"])  # type: ignore[arg-type]
            if not profile.in_domain(plan.domain) or amount < money_floor(plan.floor_usd, currency):
                continue
            signals.append(
                life_signal(
                    plan.signal_type,
                    predicate_key("new", plan.domain, recurrence.subject_key),
                    recurrence.subject_display,
                    {
                        "domain": plan.domain,
                        "label": plan.label,
                        "cadence": measurement["cadence"],
                        "amount_median": amount,
                        "currency": currency,
                    },
                    recurrence.evidence,
                    0.6,
                    Certainty.POSSIBLE,
                    plan.life_domain,
                    first_seen,
                )
            )
            break
    return signals


def housing_cost_changes(
    spend: list[Txn], facts: list[FinancialFact], profiles: dict[str, MerchantProfile]
) -> list[Signal]:
    """Rent or mortgage moved 8% or more: a renewal, a refinance or a move."""
    by_merchant: dict[str, list[Txn]] = defaultdict(list)
    for txn in spend:
        by_merchant[txn.merchant_key].append(txn)
    signals = []
    for fact in facts:
        prior = float(fact.structured.get("amount_median") or 0.0)  # type: ignore[arg-type]
        members = by_merchant.get(fact.subject_key, [])
        profile = profiles.get(fact.subject_key)
        if (
            fact.status is FactStatus.RETIRED
            or fact.structured.get("direction") != "debit"
            or prior <= 0
            or not members
            or profile is None
            or not profile.in_domain("housing")
        ):
            continue
        new_amount = float(median(txn.amount for txn in members))
        change = (new_amount - prior) / prior
        if abs(change) < HOUSING_CHANGE_SHARE:
            continue
        signals.append(
            life_signal(
                SIG_LIFE_HOUSING_COST_CHANGE,
                predicate_key("housing_change", fact.subject_key, members[-1].posted_at),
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
                "home",
                members[-1].posted_at,
            )
        )
    return signals


def financial_stress(spend: list[Txn], profiles: dict[str, MerchantProfile]) -> list[Signal]:
    """Discretionary spend in the second half of the window dropped 35% or more."""
    discretionary = sorted(
        (txn for txn in spend if _in_domain(profiles, txn, "discretionary")),
        key=lambda txn: txn.posted_at,
    )
    if len(discretionary) < MIN_DISCRETIONARY:
        return []
    start, end = discretionary[0].posted_at, discretionary[-1].posted_at
    midpoint = start + (end - start) / 2
    before = [txn for txn in discretionary if txn.posted_at <= midpoint]
    after = [txn for txn in discretionary if txn.posted_at > midpoint]
    if len(before) < MIN_DISCRETIONARY_BEFORE or len(after) < MIN_DISCRETIONARY_AFTER:
        return []
    before_total = sum(txn.amount for txn in before)
    after_total = sum(txn.amount for txn in after)
    drop = (before_total - after_total) / before_total
    if drop < STRESS_DROP_SHARE:
        return []
    return [
        life_signal(
            SIG_LIFE_FINANCIAL_STRESS,
            predicate_key("discretionary_drop", end.isoformat()),
            "Discretionary spending drop",
            {
                "before_total": round(before_total, 2),
                "after_total": round(after_total, 2),
                "drop_share": round(drop, 4),
                "window_start": start.isoformat(),
                "window_end": end.isoformat(),
                "currency": discretionary[-1].currency,
            },
            after,
            0.5,
            Certainty.POSSIBLE,
            "money",
            end,
        )
    ]


def detect_life_events(
    txns: list[Txn],
    cancelled: set[str],
    recurrences: list[Signal],
    facts: list[FinancialFact],
    profiles: dict[str, MerchantProfile],
) -> list[Signal]:
    spend = _spend(txns, cancelled)
    window_start = min((txn.posted_at for txn in txns), default=None)
    return [
        *domain_clusters(spend, profiles),
        *new_commitments(recurrences, facts, window_start, profiles),
        *housing_cost_changes(spend, facts, profiles),
        *financial_stress(spend, profiles),
    ]
