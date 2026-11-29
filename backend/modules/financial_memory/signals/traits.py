"""Behavioural traits: who the user is, financially.

A trait is a boolean predicate (`buys_at_mcdonalds: true`). The predicate is the identity, so
a later flip (a brand switch) updates the same fact. Every threshold needs both a count and a
share: one loud week must not establish a habit.
"""

import unicodedata
from collections import Counter, defaultdict
from statistics import median

from contracts.financial_memory import OTHER_CATEGORY, FactStatus, FinancialFact, MerchantProfile
from core.category_labels import category_label
from modules.financial_memory.normalize import UNRESOLVED
from modules.financial_memory.signals.stats import (
    is_round_amount,
    mad,
    make_signal,
    money_floor,
    predicate_key,
    window_span_days,
)
from modules.financial_memory.types import (
    DIM_CARD_BEHAVIOR,
    DIM_CATEGORY_PREFERENCE,
    DIM_CHANNEL_PREFERENCE,
    DIM_MERCHANT_AFFINITY,
    DIM_SERVICE_USAGE,
    DIM_SOCIAL_FINANCIAL,
    DIM_SPENDING_STYLE,
    DIM_TEMPORAL_RHYTHM,
    SIG_TRAIT_BRAND_SWITCH,
    SIG_TRAIT_CARD_CHARGE,
    SIG_TRAIT_CATEGORY_PREFERENCE,
    SIG_TRAIT_CHANNEL,
    SIG_TRAIT_DAY_OF_WEEK,
    SIG_TRAIT_MERCHANT_AFFINITY,
    SIG_TRAIT_ROUND_AMOUNT,
    SIG_TRAIT_SERVICE_USAGE,
    SIG_TRAIT_SOCIAL_TRANSFER,
    SIG_TRAIT_TICKET_SIZE,
    SIG_TRAIT_VOLATILITY,
    Signal,
    Txn,
    weekday_label,
)

MIN_OBSERVATIONS = 3
MIN_CATEGORY_OBSERVATIONS = 6
MIN_CLUSTER_OBSERVATIONS = 5
MIN_ROUND_OBSERVATIONS = 4
MIN_CHANNEL_OBSERVATIONS = 8
DOMINANCE_SHARE = 0.60
CLUSTER_SHARE = 0.50
ROUND_SHARE = 0.50
CHANNEL_SHARE = 0.70
VOLATILITY_HIGH = 0.45
VOLATILITY_LOW = 0.12
PREMIUM_TICKET_USD = 120.0
BUDGET_TICKET_USD = 35.0
MIN_BRAND_SWITCH_WINDOW_DAYS = 45
"""Absence only means something over a full monthly cycle plus tolerance."""

CONFIDENCE_CEILING = 0.9
CLUSTER_CEILING = 0.85
AFFINITY_BASE = 0.5
PER_OBSERVATION = 0.05
PREFERENCE_BASE = 0.45
PREFERENCE_SHARE_WEIGHT = 0.5
CLUSTER_BASE = 0.4
CLUSTER_SHARE_WEIGHT = 0.5
CHANNEL_BASE = 0.45
CHANNEL_SHARE_WEIGHT = 0.4
SOCIAL_BASE = 0.5
BRAND_SWITCH_CONFIDENCE = 0.6
STYLE_CONFIDENCE = 0.6
ROUND_CONFIDENCE = 0.55
SERVICE_USAGE_CONFIDENCE = 0.9
CARD_CHARGE_CONFIDENCE = 0.9
CARD_CHARGE_KEYWORDS = (
    ("late_interest", ("interes de mora", "intereses de mora", "interes moratorio")),
    ("interest", ("interes",)),
    ("international_fee", ("comision compra internacional",)),
    ("account_fee", ("comision", "cobro adm", "administracion mensual", "mantencion")),
    ("tax", ("impuesto",)),
)
"""Ordered: the first family whose keyword matches wins, so "mora" beats plain interest."""
CARD_CHARGE_LABELS = {
    "late_interest": "intereses de mora",
    "interest": "intereses",
    "international_fee": "comisiones por compras internacionales",
    "account_fee": "comisiones de administración",
    "tax": "impuestos",
}
TICKET_STYLE_LABELS = {"premium": "premium", "budget": "económico"}
VOLATILITY_LABELS = {"volatile": "variable", "stable": "estable"}
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _trait(
    signal_type: str,
    predicate: str,
    display: str,
    dimension: str,
    measurement: dict[str, object],
    evidence: list[Txn],
    confidence: float,
    value: bool = True,
) -> Signal:
    body = {"predicate": predicate, "value": value, "trait_type": signal_type, **measurement}
    return make_signal(signal_type, predicate, display, body, evidence, confidence, dimension)


def _spend(txns: list[Txn], cancelled: set[str], profiles: dict[str, MerchantProfile]) -> list[Txn]:
    """Debits that buy something from a merchant: the denominator of every trait."""
    return [
        txn
        for txn in txns
        if txn.is_debit
        and txn.id not in cancelled
        and not txn.is_own_transfer
        and txn.merchant_key != UNRESOLVED
        and _profile(profiles, txn).is_merchant_spend
        and not _profile(profiles, txn).is_person
        and card_charge_family(txn.description) is None
    ]


def _profile(profiles: dict[str, MerchantProfile], txn: Txn) -> MerchantProfile:
    return profiles.get(txn.merchant_key) or MerchantProfile.silent_default(txn.merchant_key)


def _by_category(spend: list[Txn]) -> dict[tuple[str, str], list[Txn]]:
    grouped: dict[tuple[str, str], list[Txn]] = defaultdict(list)
    for txn in spend:
        if txn.category and txn.category != OTHER_CATEGORY:
            grouped[(txn.category, txn.currency)].append(txn)
    return grouped


def merchant_usage(spend: list[Txn]) -> list[Signal]:
    """Every brand the user paid: `uses_x` below the habit floor, `buys_at_x` from it.

    Grouped by brand, not by merchant key: "UBER *TRIP" and "UBER *EATS" are one Uber."""
    by_brand: dict[str, list[Txn]] = defaultdict(list)
    for txn in spend:
        by_brand[predicate_key(txn.brand_display) or txn.merchant_key].append(txn)
    return [_merchant_usage_signal(brand, members) for brand, members in by_brand.items()]


def _merchant_usage_signal(brand_key: str, members: list[Txn]) -> Signal:
    main_currency = Counter(txn.currency for txn in members).most_common(1)[0][0]
    purchases = [txn for txn in members if txn.currency == main_currency]
    last = purchases[-1]
    merchant_key = Counter(txn.merchant_key for txn in purchases).most_common(1)[0][0]
    is_habit = len(purchases) >= MIN_OBSERVATIONS
    measurement = {
        "merchant_key": merchant_key,
        "merchant_display": last.brand_display,
        "observations": len(purchases),
        "amount_median": round(float(median(txn.amount for txn in purchases)), 2),
        "amount_total": round(sum(txn.amount for txn in purchases), 2),
        "months_active": _distinct_months(purchases),
        "category": last.category,
        "first_seen": purchases[0].posted_at.isoformat(),
        "last_seen": last.posted_at.isoformat(),
        "currency": main_currency,
    }
    if is_habit:
        return _trait(
            SIG_TRAIT_MERCHANT_AFFINITY,
            predicate_key("buys_at", brand_key),
            last.brand_display,
            DIM_MERCHANT_AFFINITY,
            measurement,
            purchases,
            min(CONFIDENCE_CEILING, AFFINITY_BASE + PER_OBSERVATION * len(purchases)),
        )
    return _trait(
        SIG_TRAIT_SERVICE_USAGE,
        predicate_key("uses", brand_key),
        last.brand_display,
        DIM_SERVICE_USAGE,
        measurement,
        purchases,
        SERVICE_USAGE_CONFIDENCE,
    )


def card_charges(txns: list[Txn]) -> list[Signal]:
    """What the card itself charged: interest, late interest, fees and taxes, per family.

    The descriptor decides, not the merchant classifier, which sometimes calls a fee an own
    transfer."""
    by_family: dict[tuple[str, str], list[Txn]] = defaultdict(list)
    for txn in txns:
        family = card_charge_family(txn.description)
        if txn.is_debit and family is not None:
            by_family[(family, txn.currency)].append(txn)
    window_months = _distinct_months(txns)
    return [
        _card_charge_signal(family, currency, members, window_months)
        for (family, currency), members in by_family.items()
    ]


def card_charge_family(description: str) -> str | None:
    folded = _fold(description)
    return next(
        (family for family, keywords in CARD_CHARGE_KEYWORDS if any(k in folded for k in keywords)),
        None,
    )


def _card_charge_signal(
    family: str, currency: str, members: list[Txn], window_months: int
) -> Signal:
    charged_months = _distinct_months(members)
    total = round(sum(txn.amount for txn in members), 2)
    return _trait(
        SIG_TRAIT_CARD_CHARGE,
        predicate_key("card_charges", family, currency),
        CARD_CHARGE_LABELS[family],
        DIM_CARD_BEHAVIOR,
        {
            "charge_family": family,
            "observations": len(members),
            "months_charged": charged_months,
            "months_in_window": window_months,
            "amount_total": total,
            "amount_per_month": round(total / charged_months, 2),
            "first_seen": members[0].posted_at.isoformat(),
            "last_seen": members[-1].posted_at.isoformat(),
            "currency": currency,
        },
        members,
        CARD_CHARGE_CONFIDENCE,
    )


def _distinct_months(txns: list[Txn]) -> int:
    return len({(txn.posted_at.year, txn.posted_at.month) for txn in txns})


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def category_preference(spend: list[Txn]) -> list[Signal]:
    """One merchant dominates its category: "prefers Uber over Cabify"."""
    signals = []
    for (category, currency), members in _by_category(spend).items():
        if len(members) < MIN_CATEGORY_OBSERVATIONS:
            continue
        counts = Counter(txn.merchant_key for txn in members)
        (top_key, top_count), *others = counts.most_common()
        share = top_count / len(members)
        if share < DOMINANCE_SHARE:
            continue
        display = {txn.merchant_key: txn.brand_display for txn in members}
        preferred = [txn for txn in members if txn.merchant_key == top_key]
        signals.append(
            _trait(
                SIG_TRAIT_CATEGORY_PREFERENCE,
                predicate_key("prefers", top_key, "for", category),
                f"{display[top_key]} en {category_label(category)}",
                DIM_CATEGORY_PREFERENCE,
                {
                    "category": category,
                    "preferred_merchant": display[top_key],
                    "preferred_merchant_key": top_key,
                    "share": round(share, 4),
                    "observations": len(members),
                    "alternatives": len(others),
                    "runner_up": display[others[0][0]] if others else None,
                    "currency": currency,
                },
                preferred,
                min(CONFIDENCE_CEILING, PREFERENCE_BASE + share * PREFERENCE_SHARE_WEIGHT),
            )
        )
    return signals


def brand_switch(spend: list[Txn], facts: list[FinancialFact]) -> list[Signal]:
    """A stored affinity whose merchant vanished while a same-category merchant appeared."""
    if window_span_days(spend) < MIN_BRAND_SWITCH_WINDOW_DAYS:
        return []
    present = {txn.merchant_key for txn in spend}
    signals = []
    for fact in facts:
        structured = fact.structured
        is_live_affinity = (
            fact.status is not FactStatus.RETIRED
            and structured.get("trait_type") == SIG_TRAIT_MERCHANT_AFFINITY
            and structured.get("value") is True
        )
        old_key, category = structured.get("merchant_key"), structured.get("category")
        if not is_live_affinity or not old_key or old_key in present:
            continue
        replacements = [txn for txn in spend if txn.category == category and category]
        if not replacements:
            continue
        new_key, _ = Counter(txn.merchant_key for txn in replacements).most_common(1)[0]
        evidence = [txn for txn in replacements if txn.merchant_key == new_key]
        old_display = str(structured.get("merchant_display") or old_key)
        signals.append(
            _trait(
                SIG_TRAIT_BRAND_SWITCH,
                fact.subject_key,
                old_display,
                DIM_MERCHANT_AFFINITY,
                {
                    "trait_type": SIG_TRAIT_MERCHANT_AFFINITY,
                    "merchant_key": old_key,
                    "merchant_display": old_display,
                    "category": category,
                    "switched_to": evidence[-1].brand_display,
                    "switched_to_key": new_key,
                    "observations": 0,
                },
                evidence,
                BRAND_SWITCH_CONFIDENCE,
                value=False,
            )
        )
    return signals


def day_of_week(spend: list[Txn]) -> list[Signal]:
    """One weekday dominates a category: "buys groceries on Sundays"."""
    signals = []
    for (category, currency), members in _by_category(spend).items():
        if len(members) < MIN_CLUSTER_OBSERVATIONS:
            continue
        weekday, matching = Counter(txn.posted_at.weekday() for txn in members).most_common(1)[0]
        share = matching / len(members)
        if share < CLUSTER_SHARE:
            continue
        name = WEEKDAYS[weekday]
        signals.append(
            _trait(
                SIG_TRAIT_DAY_OF_WEEK,
                predicate_key("spends_on", name, "for", category),
                f"{category_label(category)} los {weekday_label(name)}",
                DIM_TEMPORAL_RHYTHM,
                {
                    "category": category,
                    "day_of_week": name,
                    "share": round(share, 4),
                    "observations": len(members),
                    "currency": currency,
                },
                [txn for txn in members if txn.posted_at.weekday() == weekday],
                min(CLUSTER_CEILING, CLUSTER_BASE + share * CLUSTER_SHARE_WEIGHT),
            )
        )
    return signals


def spending_style(spend: list[Txn]) -> list[Signal]:
    """Ticket size, volatility and round amounts, per category and currency."""
    signals: list[Signal] = []
    for (category, currency), members in _by_category(spend).items():
        if len(members) < MIN_CATEGORY_OBSERVATIONS:
            continue
        amount_median = float(median(txn.amount for txn in members))
        dispersion = mad([txn.amount for txn in members], amount_median) / amount_median
        for detector in (_ticket_size, _volatility, _round_amounts):
            signal = detector(category, currency, members, amount_median, dispersion)
            if signal is not None:
                signals.append(signal)
    return signals


def _ticket_size(
    category: str, currency: str, members: list[Txn], amount_median: float, _: float
) -> Signal | None:
    if amount_median >= money_floor(PREMIUM_TICKET_USD, currency):
        style = "premium"
    elif amount_median <= money_floor(BUDGET_TICKET_USD, currency):
        style = "budget"
    else:
        return None
    return _trait(
        SIG_TRAIT_TICKET_SIZE,
        predicate_key("is", style, "spender_in", category),
        f"gasto {TICKET_STYLE_LABELS[style]} en {category_label(category)}",
        DIM_SPENDING_STYLE,
        {
            "category": category,
            "style": style,
            "amount_median": round(amount_median, 2),
            "observations": len(members),
            "currency": currency,
        },
        members,
        STYLE_CONFIDENCE,
    )


def _volatility(
    category: str, currency: str, members: list[Txn], amount_median: float, dispersion: float
) -> Signal | None:
    """MAD over median, so one large purchase does not make a steady habit look impulsive."""
    if dispersion >= VOLATILITY_HIGH:
        volatility = "volatile"
    elif dispersion <= VOLATILITY_LOW:
        volatility = "stable"
    else:
        return None
    return _trait(
        SIG_TRAIT_VOLATILITY,
        predicate_key("is", volatility, "in", category),
        f"gasto {VOLATILITY_LABELS[volatility]} en {category_label(category)}",
        DIM_SPENDING_STYLE,
        {
            "category": category,
            "volatility": volatility,
            "relative_dispersion": round(dispersion, 4),
            "observations": len(members),
            "currency": currency,
        },
        members,
        STYLE_CONFIDENCE,
    )


def _round_amounts(
    category: str, currency: str, members: list[Txn], amount_median: float, _: float
) -> Signal | None:
    rounded = [txn for txn in members if is_round_amount(txn.amount, currency)]
    share = len(rounded) / len(members)
    if len(rounded) < MIN_ROUND_OBSERVATIONS or share < ROUND_SHARE:
        return None
    return _trait(
        SIG_TRAIT_ROUND_AMOUNT,
        predicate_key("uses_round_amounts_in", category),
        f"montos redondos en {category_label(category)}",
        DIM_SPENDING_STYLE,
        {
            "category": category,
            "share": round(share, 4),
            "observations": len(members),
            "currency": currency,
        },
        rounded,
        ROUND_CONFIDENCE,
    )


def channel_preference(spend: list[Txn], profiles: dict[str, MerchantProfile]) -> list[Signal]:
    """Online or in person. The channel is the classifier's `is_online` answer."""
    if len(spend) < MIN_CHANNEL_OBSERVATIONS:
        return []
    online = [txn for txn in spend if _profile(profiles, txn).is_online]
    share_online = len(online) / len(spend)
    if share_online >= CHANNEL_SHARE:
        channel, members, share = "online", online, share_online
    elif 1 - share_online >= CHANNEL_SHARE:
        channel, share = "in_store", 1 - share_online
        members = [txn for txn in spend if not _profile(profiles, txn).is_online]
    else:
        return []
    return [
        _trait(
            SIG_TRAIT_CHANNEL,
            predicate_key("shops", channel),
            "en línea" if channel == "online" else "en persona",
            DIM_CHANNEL_PREFERENCE,
            {"channel": channel, "share": round(share, 4), "observations": len(spend)},
            members,
            min(CLUSTER_CEILING, CHANNEL_BASE + share * CHANNEL_SHARE_WEIGHT),
        )
    ]


def social_transfer(
    txns: list[Txn], cancelled: set[str], profiles: dict[str, MerchantProfile]
) -> list[Signal]:
    """Repeat transfers with one person. Only a counterparty the classifier calls a person."""
    by_person: dict[str, list[Txn]] = defaultdict(list)
    for txn in txns:
        if txn.id not in cancelled and _profile(profiles, txn).is_person:
            by_person[txn.merchant_key].append(txn)
    signals = []
    for key, members in by_person.items():
        if key == UNRESOLVED or len(members) < MIN_OBSERVATIONS:
            continue
        two_way = len({txn.direction for txn in members}) == 2
        signals.append(
            _trait(
                SIG_TRAIT_SOCIAL_TRANSFER,
                predicate_key("shares_expenses_with" if two_way else "transfers_money_with", key),
                members[-1].brand_display,
                DIM_SOCIAL_FINANCIAL,
                {
                    "counterparty": members[-1].brand_display,
                    "counterparty_key": key,
                    "observations": len(members),
                    "two_way": two_way,
                    "currency": members[-1].currency,
                },
                members,
                min(CLUSTER_CEILING, SOCIAL_BASE + PER_OBSERVATION * len(members)),
            )
        )
    return signals


def detect_traits(
    txns: list[Txn],
    cancelled: set[str],
    profiles: dict[str, MerchantProfile],
    facts: list[FinancialFact],
) -> list[Signal]:
    spend = _spend(txns, cancelled, profiles)
    return [
        *merchant_usage(spend),
        *card_charges(txns),
        *category_preference(spend),
        *brand_switch(spend, facts),
        *day_of_week(spend),
        *spending_style(spend),
        *channel_preference(spend, profiles),
        *social_transfer(txns, cancelled, profiles),
    ]
