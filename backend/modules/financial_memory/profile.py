"""The financial profile that the agents and the calendar planner read."""

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from statistics import median

from contracts.financial_memory import (
    Cadence,
    CommitmentKind,
    FactStatus,
    FinancialEvent,
    FinancialFact,
    FinancialProfile,
    MerchantProfile,
    MerchantSpend,
    SubscriptionView,
)
from contracts.money import Currency, Money
from contracts.statements import BankRef
from modules.financial_memory.normalize import UNRESOLVED
from modules.financial_memory.signals.stats import day_gaps
from modules.financial_memory.types import DIM_COMMITMENT, DIM_INCOME_PROFILE, Txn

TOP_MERCHANTS = 10
DAYS_PER_MONTH = 30.4
LIVE_STATUSES = (FactStatus.ACTIVE, FactStatus.WEAKENING)


def build_profile(
    banks: list[BankRef],
    txns: list[Txn],
    profiles: dict[str, MerchantProfile],
    facts: list[FinancialFact],
    events: list[FinancialEvent],
) -> FinancialProfile:
    live = [fact for fact in facts if fact.status in LIVE_STATUSES]
    spend = [txn for txn in txns if _is_merchant_spend(txn, profiles)]
    return FinancialProfile(
        banks=banks,
        cards=sorted({txn.card_last4 for txn in txns if txn.card_last4}),
        subscriptions=_subscriptions(live, profiles),
        top_merchants=_top_merchants(spend, profiles),
        category_shares=_category_shares(spend),
        salary_day=_salary_day(live),
        facts=[fact for fact in facts if fact.status is not FactStatus.RETIRED],
        recent_events=events,
    )


def _is_merchant_spend(txn: Txn, profiles: dict[str, MerchantProfile]) -> bool:
    profile = profiles.get(txn.merchant_key)
    return (
        txn.is_debit
        and not txn.is_own_transfer
        and txn.merchant_key != UNRESOLVED
        and (profile is None or (profile.is_merchant_spend and not profile.is_person))
    )


def _money(amount: float, currency: object) -> Money:
    return Money(amount=Decimal(str(round(amount, 2))), currency=Currency(str(currency)))


def _subscriptions(
    facts: list[FinancialFact], profiles: dict[str, MerchantProfile]
) -> list[SubscriptionView]:
    views = []
    for fact in facts:
        structured = fact.structured
        if (
            fact.dimension != DIM_COMMITMENT
            or structured.get("commitment_kind") != CommitmentKind.SUBSCRIPTION
        ):
            continue
        profile = profiles.get(fact.subject_key)
        views.append(
            SubscriptionView(
                subject_key=fact.subject_key,
                display=fact.subject_display,
                amount=_money(float(structured["amount_median"]), structured["currency"]),
                cadence=Cadence(str(structured["cadence"])),
                expected_next=date.fromisoformat(str(structured["expected_next"])),
                bank_slug=structured.get("bank_slug"),
                card_last4=structured.get("card_last4"),
                discount_worthy=profile.discount_worthy if profile else 0.0,
            )
        )
    return sorted(views, key=lambda view: view.expected_next)


def _months(txns: list[Txn]) -> float:
    span = (max(txn.posted_at for txn in txns) - min(txn.posted_at for txn in txns)).days
    return max(1.0, span / DAYS_PER_MONTH)


def _top_merchants(spend: list[Txn], profiles: dict[str, MerchantProfile]) -> list[MerchantSpend]:
    if not spend:
        return []
    months = _months(spend)
    by_merchant: dict[str, list[Txn]] = defaultdict(list)
    for txn in spend:
        by_merchant[txn.merchant_key].append(txn)
    rows = []
    for key, members in by_merchant.items():
        profile = profiles.get(key)
        gaps = day_gaps([txn.posted_at for txn in members])
        rows.append(
            MerchantSpend(
                subject_key=key,
                display=members[-1].brand_display,
                spend_category=members[-1].category or "other",
                monthly_amount=_money(
                    sum(txn.amount for txn in members) / months, members[-1].currency
                ),
                visits_per_month=round(len(members) / months, 2),
                median_gap_days=float(median(gaps)) if gaps else None,
                discount_worthy=profile.discount_worthy if profile else 0.0,
            )
        )
    rows.sort(key=lambda row: row.monthly_amount.amount, reverse=True)
    return rows[:TOP_MERCHANTS]


def _category_shares(spend: list[Txn]) -> dict[str, float]:
    """Share of debits per category, in the main currency of the window."""
    if not spend:
        return {}
    currency = Counter(txn.currency for txn in spend).most_common(1)[0][0]
    totals: dict[str, float] = defaultdict(float)
    for txn in spend:
        if txn.currency == currency:
            totals[txn.category or "other"] += txn.amount
    grand_total = sum(totals.values())
    return {
        category: round(total / grand_total, 4)
        for category, total in sorted(totals.items(), key=lambda item: -item[1])
    }


def _salary_day(facts: list[FinancialFact]) -> int | None:
    """The day of the month of the largest recurring income."""
    incomes = [
        fact
        for fact in facts
        if fact.dimension == DIM_INCOME_PROFILE and fact.structured.get("cadence")
    ]
    if not incomes:
        return None
    salary = max(incomes, key=lambda fact: float(fact.structured.get("amount_median") or 0))
    day = salary.structured.get("day_of_month")
    if day is None and salary.structured.get("last_seen"):
        day = date.fromisoformat(str(salary.structured["last_seen"])).day
    return int(day) if day is not None else None
