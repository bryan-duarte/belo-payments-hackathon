"""Fixed Spanish text for the memories whose content is a measurement.

Code writes these, not the model: every count and amount must be exact, and a rerun on the
same rows must give the same text.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from contracts.financial_memory import OTHER_CATEGORY, FinancialEvent
from contracts.memory import MEMORY_TEXT_MAX_CHARS
from contracts.money import Currency
from core.category_labels import category_label
from core.money_format import WHOLE_UNIT, WHOLE_UNIT_CURRENCIES, format_amount
from modules.financial_memory.types import (
    SIG_TRAIT_CARD_CHARGE,
    SIG_TRAIT_MERCHANT_AFFINITY,
    SIG_TRAIT_SERVICE_USAGE,
)

SPANISH_MONTHS = (
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sept",
    "oct",
    "nov",
    "dic",
)
CHARGE_MEANINGS = {
    "interest": " Señal de que no siempre paga el total de la tarjeta.",
    "late_interest": " Señal de que pagó la tarjeta después del vencimiento.",
}
EVENT_SEPARATOR = " · "
EVENT_TOPICS = {
    "life_stage": "cambio de vida",
    "health": "salud",
    "travel": "viaje",
    "income_event": "ingreso",
    "commitment_change": "cargo recurrente",
    "milestone": "hito",
    "anomaly": "gasto inusual",
    "celebration": "celebración",
}


def measured_statement(trait_type: str, display: str, structured: dict[str, object]) -> str:
    """`trait_type` is one of MEASURED_TRAIT_TYPES."""
    return MEASURED_TEXT_BY_TRAIT[trait_type](display, structured)


def event_memory_text(event: FinancialEvent) -> str:
    heading = f"{month_label(event.occurred_at)}{EVENT_SEPARATOR}{event.title}"
    text = f"{heading}. {event.narrative}" if event.narrative else heading
    return text[:MEMORY_TEXT_MAX_CHARS]


def event_topic(event: FinancialEvent) -> str:
    return EVENT_TOPICS.get(event.event_type, "")


def month_label(day: date) -> str:
    return f"{SPANISH_MONTHS[day.month - 1]} {day.year}"


def _service_usage(display: str, structured: dict[str, object]) -> str:
    subject = _subject(display, structured)
    first, last = _day(structured["first_seen"]), _day(structured["last_seen"])
    total = _money(structured["amount_total"], structured["currency"])
    if int(str(structured["observations"])) == 1:
        return f"El usuario usó {subject} 1 vez, en {month_label(last)}: {total}."
    return (
        f"El usuario usó {subject} {structured['observations']} veces entre "
        f"{month_label(first)} y {month_label(last)}: {total} en total."
    )


def _merchant_affinity(display: str, structured: dict[str, object]) -> str:
    currency = structured["currency"]
    return (
        f"El usuario usa {_subject(display, structured)} seguido: "
        f"{structured['observations']} compras en {_months(structured['months_active'])}, "
        f"{_money(structured['amount_total'], currency)} en total, cerca de "
        f"{_money(structured['amount_median'], currency)} por compra. "
        f"Última vez: {month_label(_day(structured['last_seen']))}."
    )


def _card_charge(display: str, structured: dict[str, object]) -> str:
    currency = structured["currency"]
    meaning = CHARGE_MEANINGS.get(str(structured["charge_family"]), "")
    total = _money(structured["amount_total"], currency)
    per_month = _money(structured["amount_per_month"], currency)
    return (
        f"El usuario pagó {display} de la tarjeta en {structured['months_charged']} de "
        f"{_months(structured['months_in_window'])}: {total} en total, cerca de {per_month} "
        f"por mes.{meaning}"
    )


def _subject(display: str, structured: dict[str, object]) -> str:
    category = str(structured.get("category") or OTHER_CATEGORY)
    if category == OTHER_CATEGORY:
        return display
    return f"{display} ({category_label(category)})"


def _money(amount: object, currency: object) -> str:
    code = Currency(str(currency))
    value = Decimal(str(amount))
    shown = (
        value.quantize(WHOLE_UNIT, rounding=ROUND_HALF_UP)
        if code in WHOLE_UNIT_CURRENCIES
        else value
    )
    return f"{format_amount(shown, code)} {code.value}"


def _months(count: object) -> str:
    return "1 mes" if int(str(count)) == 1 else f"{count} meses"


def _day(iso_day: object) -> date:
    return date.fromisoformat(str(iso_day))


MEASURED_TEXT_BY_TRAIT = {
    SIG_TRAIT_SERVICE_USAGE: _service_usage,
    SIG_TRAIT_MERCHANT_AFFINITY: _merchant_affinity,
    SIG_TRAIT_CARD_CHARGE: _card_charge,
}
