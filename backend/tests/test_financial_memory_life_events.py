from datetime import date

from contracts.financial_memory import MerchantProfile
from modules.financial_memory.normalize import build_txns
from modules.financial_memory.salience import SalienceScorer
from modules.financial_memory.signals import detect_signals
from tests.financial_fixtures import FakeDecisions, row


def _profile(key: str, domains: tuple[str, ...]) -> MerchantProfile:
    return MerchantProfile(merchant_key=key, spend_category="health", life_domains=domains)


def test_pharmacy_clinic_and_lab_within_three_weeks_give_a_possible_medical_event() -> None:
    rows = [
        row("FARMACIAS CRUZ VERDE", 18_000, date(2026, 10, 2)),
        row("CLINICA ALEMANA", 85_000, date(2026, 10, 9)),
        row("LABORATORIO BLANCO", 32_000, date(2026, 10, 20)),
    ]
    profiles = {
        key: _profile(key, ("medical",))
        for key in ("farmacias_cruz_verde", "clinica_alemana", "laboratorio_blanco")
    }
    signals = detect_signals(build_txns(rows, profiles), profiles, [], date(2026, 11, 28))
    [medical] = [signal for signal in signals if signal.type == "life_medical_cluster"]
    assert medical.measurement["certainty"] == "possible"
    assert medical.measurement["merchant_count"] == 3


def test_one_pharmacy_alone_is_no_event() -> None:
    rows = [row("FARMACIAS CRUZ VERDE", 18_000, date(2026, 10, d)) for d in (2, 9, 16)]
    profiles = {"farmacias_cruz_verde": _profile("farmacias_cruz_verde", ("medical",))}
    signals = detect_signals(build_txns(rows, profiles), profiles, [], date(2026, 11, 28))
    assert not [signal for signal in signals if signal.type == "life_medical_cluster"]


async def test_salience_is_the_score_over_ten_and_half_on_failure() -> None:
    rows = [row("FALABELLA", 900_000, date(2026, 10, 1))]
    signals = detect_signals(build_txns(rows, {}), {}, [], date(2026, 11, 28))
    [signal] = [s for s in signals if s.type != "trait_service_usage"]
    assert await SalienceScorer(FakeDecisions(score=8)).importance(signal) == 0.8
    assert await SalienceScorer(FakeDecisions(score=None)).importance(signal) == 0.5
