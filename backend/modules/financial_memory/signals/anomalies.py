"""One-off and calendar-anchored debits: amount profiles, anomalies, acquisitions, anchors."""

from collections import Counter, defaultdict
from statistics import median

from contracts.financial_memory import OTHER_CATEGORY, Certainty, MerchantProfile
from core.category_labels import category_label
from modules.financial_memory.signals.recurrence import excluded_from_flows
from modules.financial_memory.signals.stats import life_signal, mad, make_signal, money_floor
from modules.financial_memory.types import (
    DIM_CYCLE_ANCHOR,
    DIM_INCOME_PROFILE,
    DIM_SPENDING_STYLE,
    SIG_ACQUISITION,
    SIG_AMOUNT_PROFILE,
    SIG_DAY_OF_MONTH_ANCHOR,
    SIG_SPEND_ANOMALY,
    Signal,
    Txn,
)

MIN_PROFILE_OBSERVATIONS = 10
ANOMALY_MAD_MULTIPLE = 4
ANOMALY_P75_MULTIPLE = 3
ANOMALY_FLOOR_USD = 100.0
ACQUISITION_FLOOR_USD = 200.0
ANCHOR_TOLERANCE_DAYS = 2
MIN_ANCHOR_OCCURRENCES = 3


def amount_profiles(txns: list[Txn], cancelled: set[str]) -> list[Signal]:
    """Spend statistics per (category, currency) with 10 or more debits."""
    groups: dict[tuple[str, str], list[Txn]] = defaultdict(list)
    for txn in txns:
        if txn.is_debit and txn.id not in cancelled and not txn.is_own_transfer:
            if txn.category and txn.category != OTHER_CATEGORY:
                groups[(txn.category, txn.currency)].append(txn)
    signals = []
    for (category, currency), members in groups.items():
        if len(members) < MIN_PROFILE_OBSERVATIONS:
            continue
        amounts = sorted(txn.amount for txn in members)
        center = float(median(amounts))
        signals.append(
            make_signal(
                SIG_AMOUNT_PROFILE,
                f"{category}_{currency.lower()}",
                category_label(category),
                {
                    "category": category,
                    "currency": currency,
                    "median": round(center, 2),
                    "p75": amounts[int(len(amounts) * 0.75)],
                    "p90": amounts[int(len(amounts) * 0.90)],
                    "mad": round(mad(amounts, center), 2),
                    "observations": len(members),
                },
                members,
                0.55,
                DIM_SPENDING_STYLE,
                extra_hash=(currency,),
            )
        )
    return signals


def spend_anomalies(profiles: list[Signal]) -> list[Signal]:
    """A debit above median + 4 MAD, above 3x the p75 and above the currency floor."""
    signals = []
    for profile in profiles:
        stats = profile.measurement
        threshold = float(stats["median"]) + ANOMALY_MAD_MULTIPLE * float(stats["mad"])
        for txn in profile.evidence:
            if (
                txn.amount > threshold
                and txn.amount > ANOMALY_P75_MULTIPLE * float(stats["p75"])
                and txn.amount >= money_floor(ANOMALY_FLOOR_USD, txn.currency)
            ):
                signals.append(
                    life_signal(
                        SIG_SPEND_ANOMALY,
                        txn.merchant_key,
                        txn.brand_display,
                        {
                            "amount": txn.amount,
                            "currency": txn.currency,
                            "category": txn.category,
                            "category_median": stats["median"],
                            "category_p75": stats["p75"],
                        },
                        [txn],
                        0.7,
                        Certainty.CONFIRMED,
                        "money",
                        txn.posted_at,
                        extra_hash=(txn.id,),
                    )
                )
    return signals


def acquisitions(
    txns: list[Txn], excluded: set[str], profiles: dict[str, MerchantProfile]
) -> list[Signal]:
    """A large one-off debit that no recurrence explains. Money sent to a person buys nothing."""
    signals = []
    for txn in txns:
        profile = profiles.get(txn.merchant_key)
        if (
            not txn.is_debit
            or txn.is_own_transfer
            or txn.id in excluded
            or txn.amount < money_floor(ACQUISITION_FLOOR_USD, txn.currency)
            or (profile is not None and (profile.is_person or not profile.is_merchant_spend))
        ):
            continue
        signals.append(
            life_signal(
                SIG_ACQUISITION,
                txn.merchant_key,
                txn.brand_display,
                {"amount": txn.amount, "currency": txn.currency, "category": txn.category},
                [txn],
                0.45,
                Certainty.CONFIRMED,
                "money",
                txn.posted_at,
                extra_hash=(txn.id,),
            )
        )
    return signals


def day_of_month_anchors(txns: list[Txn], cancelled: set[str]) -> list[Signal]:
    """Flows tied to a day of the month: rent on the 1st, salary on the 25th."""
    groups: dict[tuple[str, str, str], list[Txn]] = defaultdict(list)
    for txn in txns:
        if txn.id not in cancelled and not excluded_from_flows(txn):
            groups[(txn.merchant_key, txn.direction, txn.currency)].append(txn)
    signals = []
    for (key, direction, currency), members in groups.items():
        if len(members) < MIN_ANCHOR_OCCURRENCES:
            continue
        anchor = Counter(txn.posted_at.day for txn in members).most_common(1)[0][0]
        near = [txn for txn in members if abs(txn.posted_at.day - anchor) <= ANCHOR_TOLERANCE_DAYS]
        if len(near) < MIN_ANCHOR_OCCURRENCES:
            continue
        signals.append(
            make_signal(
                SIG_DAY_OF_MONTH_ANCHOR,
                key,
                members[-1].brand_display,
                {
                    "day_of_month": anchor,
                    "currency": currency,
                    "direction": direction,
                    "occurrences": len(near),
                },
                near,
                0.5,
                DIM_INCOME_PROFILE if direction == "credit" else DIM_CYCLE_ANCHOR,
                extra_hash=(currency, direction),
            )
        )
    return signals
