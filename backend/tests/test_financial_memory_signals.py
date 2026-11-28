from datetime import date, timedelta

from contracts.financial_memory import CommitmentKind, MerchantProfile
from modules.financial_memory.normalize import build_txns
from modules.financial_memory.signals import detect_signals
from tests.financial_fixtures import row

TODAY = date(2026, 11, 28)


def _profile(key: str, **fields: object) -> MerchantProfile:
    return MerchantProfile.model_validate({"merchant_key": key, **fields}, strict=False)


def _signals(rows, profiles):
    by_key = {profile.merchant_key: profile for profile in profiles}
    return detect_signals(build_txns(rows, by_key), by_key, [], TODAY)


def _of_type(signals, signal_type):
    return [signal for signal in signals if signal.type == signal_type]


def test_three_monthly_netflix_charges_give_a_commitment() -> None:
    rows = [row("NETFLIX.COM", 7990, date(2026, month, 3)) for month in (8, 9, 10)]
    netflix = _profile("netflix_com", commitment_kind="subscription", spend_category="streaming")
    [signal] = _of_type(_signals(rows, [netflix]), "recurrence")
    assert signal.dimension == "commitment"
    assert signal.measurement["cadence"] == "monthly"
    assert signal.measurement["commitment_kind"] == CommitmentKind.SUBSCRIPTION
    assert signal.measurement["expected_next"] == "2026-11-03"


def test_recurrence_is_a_subscription_only_when_the_profile_says_so() -> None:
    rows = [row("GIMNASIO PACIFIC", 25000, date(2026, month, 5)) for month in (8, 9, 10)]
    [signal] = _of_type(_signals(rows, []), "recurrence")
    assert signal.measurement["commitment_kind"] is None


def test_five_mcdonalds_purchases_give_an_affinity() -> None:
    start = date(2026, 11, 1)
    rows = [
        row("MCDONALDS LAS CONDES 0234", 6500, start + timedelta(days=d)) for d in range(0, 25, 5)
    ]
    mcdonalds = _profile("mcdonalds", spend_category="fast_food")
    [signal] = _of_type(_signals(rows, [mcdonalds]), "trait_merchant_affinity")
    assert signal.measurement["predicate"] == "buys_at_mcdonalds"
    assert signal.dimension == "merchant_affinity"


def test_monthly_salary_gives_an_income_profile_with_its_day() -> None:
    rows = [
        row("REMUNERACION ACME SPA", 1_500_000, date(2026, month, 25), direction="credit")
        for month in (7, 8, 9, 10)
    ]
    employer = _profile("remuneracion_acme_spa", is_merchant_spend=False)
    signals = _signals(rows, [employer])
    [recurrence] = _of_type(signals, "recurrence")
    [anchor] = _of_type(signals, "day_of_month_anchor")
    assert recurrence.dimension == "income_profile"
    assert anchor.measurement["day_of_month"] == 25
    assert not _of_type(signals, "income_event")


def test_clp_thresholds_scale_with_the_currency() -> None:
    small = [row("FALABELLA", 60_000, date(2026, 10, 1))]
    large = [row("FALABELLA", 900_000, date(2026, 10, 1))]
    assert not _of_type(_signals(small, []), "acquisition")
    assert _of_type(_signals(large, []), "acquisition")


def test_spend_anomaly_needs_a_category_history() -> None:
    rows = [row("JUMBO", 30_000 + d * 100, date(2026, 9, 1) + timedelta(days=d)) for d in range(12)]
    rows.append(row("JUMBO", 400_000, date(2026, 10, 1)))
    jumbo = _profile("jumbo", spend_category="groceries")
    [anomaly] = _of_type(_signals(rows, [jumbo]), "spend_anomaly")
    assert anomaly.measurement["amount"] == 400_000
