from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from contracts.financial_memory import (
    FactStatus,
    FinancialEvent,
    FinancialFact,
    GenerationMode,
    MerchantProfile,
)
from modules.financial_memory.memory_text import event_memory_text, measured_statement
from modules.financial_memory.normalize import build_txns, display_name
from modules.financial_memory.reconcile import reconcile
from modules.financial_memory.signals import detect_signals
from tests.financial_fixtures import row

TODAY = date(2026, 11, 29)


def _plan(rows, stored: list[FinancialFact] | None = None):
    signals = detect_signals(build_txns(rows, {}), {}, stored or [], TODAY)
    return reconcile(signals, stored or [], [], GenerationMode.BACKFILL, TODAY)


def _fact(plan, fact_key: str):
    [write] = [write for write in plan.facts if write.draft.fact_key == fact_key]
    return write


def _stored(draft) -> FinancialFact:
    return FinancialFact.model_validate(
        {**draft.model_dump(), "id": uuid4(), "version": 1, "updated_at": datetime.now(UTC)}
    )


def _text(write) -> str:
    return measured_statement(
        write.signal.type, write.draft.subject_display, write.draft.structured
    )


def test_one_purchase_is_an_active_service_usage_memory() -> None:
    plan = _plan([row("SPARTA INTERNET SANTIAGO", 73_980, date(2026, 7, 27))])

    usage = _fact(plan, "service_usage#uses_sparta_internet")

    assert usage.draft.status is FactStatus.ACTIVE
    assert _text(usage) == "El usuario usó Sparta Internet 1 vez, en jul 2026: 73.980 CLP."


def test_two_purchases_give_the_period_and_the_total() -> None:
    rows = [
        row("RAPPI BOGOTA CO", 10.77, date(2026, 9, 21), currency="USD"),
        row("RAPPI BOGOTA CO", 46.32, date(2026, 7, 4), currency="USD"),
    ]

    usage = _fact(_plan(rows), "service_usage#uses_rappi_bogota")

    assert _text(usage) == (
        "El usuario usó Rappi Bogota 2 veces entre jul 2026 y sept 2026: 57,09 USD en total."
    )


def test_three_or_more_purchases_of_one_brand_are_a_habit_with_its_numbers() -> None:
    rows = [
        row(descriptor, amount, date(2026, 10, day), currency="USD")
        for descriptor, day, amount in (
            ("UBER *TRIP HELP.UBER.COM", 3, 3.09),
            ("UBER *TRIP HELP.UBE help.uber.c NL", 11, 4.14),
            ("UBER *TRIP HELP.UBER.COM", 13, 11.55),
            ("UBER *EATS HELP.UBER.COM", 19, 8.39),
        )
    ]

    habit = _fact(_plan(rows), "merchant_affinity#buys_at_uber")

    assert habit.draft.status is FactStatus.ACTIVE
    assert _text(habit) == (
        "El usuario usa Uber seguido: 4 compras en 1 mes, 27,17 USD en total, "
        "cerca de 6,27 USD por compra. Última vez: oct 2026."
    )


def test_card_interest_is_a_card_behavior_and_not_a_service() -> None:
    rows = [
        row("INTERESES ROTATIVOS", 12_046, date(2026, 3, 27)),
        row("INTERESES ROTATIVOS", 727, date(2026, 10, 28)),
        row("INTERESES DE MORA", 15, date(2026, 3, 27)),
        row("SPARTA INTERNET SANTIAGO", 73_980, date(2026, 7, 27)),
    ]

    plan = _plan(rows)

    interest = _fact(plan, "card_behavior#card_charges_interest_clp")
    late = _fact(plan, "card_behavior#card_charges_late_interest_clp")
    assert _text(interest) == (
        "El usuario pagó intereses de la tarjeta en 2 de 3 meses: 12.773 CLP en total, "
        "cerca de 6.387 CLP por mes. Señal de que no siempre paga el total de la tarjeta."
    )
    assert late.draft.structured["months_charged"] == 1
    services = {w.draft.fact_key for w in plan.facts if w.draft.dimension == "service_usage"}
    assert services == {"service_usage#uses_sparta_internet"}


def test_a_usage_that_becomes_a_habit_retires_the_usage_memory() -> None:
    first = _plan([row("SPARTA INTERNET SANTIAGO", 73_980, date(2026, 7, 27))])
    stored = [_stored(write.draft) for write in first.facts]
    rows = [row("SPARTA INTERNET SANTIAGO", 20_000, date(2026, month, 2)) for month in (8, 9, 10)]

    second = _plan(rows, stored)

    assert _fact(second, "service_usage#uses_sparta_internet").draft.status is FactStatus.RETIRED
    assert _fact(second, "merchant_affinity#buys_at_sparta_internet").is_new


def test_the_same_rows_twice_write_nothing_new() -> None:
    rows = [row("SPARTA INTERNET SANTIAGO", 73_980, date(2026, 7, 27))]
    stored = [_stored(write.draft) for write in _plan(rows).facts]

    assert _plan(rows, stored).facts == []


@pytest.mark.parametrize(
    ("descriptor", "brand"),
    [
        ("UBER *TRIP HELP.UBER.COM", "Uber"),
        ("OPENROUTER, INC OPENROUTER. US", "Openrouter"),
        ("MP *SONY TASA INT. 0,00%", "Sony"),
        ("VIAJES FALABELLA TC SANTIAGO", "Viajes Falabella"),
        ("Google CLOUD S8Gx35 650-2530000 US", "Google Cloud"),
        ("NETFLIX.COM", "Netflix"),
    ],
)
def test_display_name_is_the_brand(descriptor: str, brand: str) -> None:
    assert display_name(descriptor) == brand


def test_an_event_memory_starts_with_its_month() -> None:
    event = FinancialEvent(
        id=uuid4(),
        dedup_key="travel#x",
        event_type="travel",
        life_domain=None,
        title="Posible viaje",
        narrative="Hubo gastos de transporte en otro país.",
        importance=0.6,
        certainty="possible",
        occurred_at=date(2026, 10, 13),
        evidence={},
        structured={},
    )

    assert event_memory_text(event) == (
        "oct 2026 · Posible viaje. Hubo gastos de transporte en otro país."
    )


def test_a_card_fee_counts_even_when_the_classifier_calls_it_an_own_transfer() -> None:
    rows = [
        row("COMISION ADMINISTRACION MENSUAL", 4_123, date(2026, month, 2)) for month in (9, 10)
    ]
    fee = MerchantProfile(
        merchant_key="comision_administracion_mensual",
        is_merchant_spend=False,
        is_own_transfer=True,
    )
    profiles = {fee.merchant_key: fee}
    signals = detect_signals(build_txns(rows, profiles), profiles, [], TODAY)

    plan = reconcile(signals, [], [], GenerationMode.BACKFILL, TODAY)

    assert (
        _fact(plan, "card_behavior#card_charges_account_fee_clp").draft.status is FactStatus.ACTIVE
    )
