"""Deterministic risk score for one payment, built from named signals.

Everything here is pure: the caller passes the request, the recent history and the time the
payment was requested. Each signal carries its weight and a plain sentence, so the explanation
can list every one of them.
"""

from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from contracts.accounts import is_statement_account
from contracts.belo import BeloTransaction, TransactionDirection
from contracts.payments import DecisionInput
from contracts.policy import RiskSignal, RiskSignalName
from core.money_format import format_amount

NEW_COUNTERPARTY_WEIGHT = Decimal("0.35")
AMOUNT_SPIKE_WEIGHT = Decimal("0.30")
AMOUNT_SPIKE_HALF_WEIGHT = Decimal("0.15")
VELOCITY_WEIGHT = Decimal("0.20")
OFF_HOURS_WEIGHT = Decimal("0.15")
NO_WEIGHT = Decimal("0")

HISTORY_DAYS = 30
SPIKE_RATIO = Decimal(3)
HALF_SPIKE_RATIO = Decimal(2)
VELOCITY_WINDOW = timedelta(hours=24)
VELOCITY_MAX_DEBITS = 3
OFF_HOURS_START = 0
OFF_HOURS_END = 6
LOCAL_TIMEZONE = ZoneInfo("America/Argentina/Buenos_Aires")
SCORE_QUANTUM = Decimal("0.01")
RATIO_QUANTUM = Decimal("0.1")
AVERAGE_QUANTUM = Decimal("0.01")


def normalize_counterparty(counterparty: str) -> str:
    return " ".join(counterparty.split()).casefold()


def assess(ctx: DecisionInput) -> tuple[Decimal, tuple[RiskSignal, ...]]:
    debits = _recent_debits(ctx)
    signals = (
        _new_counterparty(ctx, debits),
        _amount_spike(ctx, debits),
        _velocity(ctx, debits),
        _off_hours(ctx),
    )
    score = sum((signal.weight for signal in signals if signal.fired), NO_WEIGHT)
    return min(score, Decimal(1)).quantize(SCORE_QUANTUM), signals


def _recent_debits(ctx: DecisionInput) -> list[BeloTransaction]:
    since = ctx.requested_at - timedelta(days=HISTORY_DAYS)
    return [
        transaction
        for transaction in ctx.history
        if transaction.direction is TransactionDirection.DEBIT
        and since <= transaction.executed_at <= ctx.requested_at
    ]


def _new_counterparty(ctx: DecisionInput, debits: list[BeloTransaction]) -> RiskSignal:
    counterparty = normalize_counterparty(ctx.request.counterparty)
    paid_before = any(
        normalize_counterparty(transaction.counterparty) == counterparty for transaction in debits
    )
    detail = (
        f"Le pagaste a {ctx.request.counterparty} en los últimos {HISTORY_DAYS} días."
        if paid_before
        else f"Primer pago a {ctx.request.counterparty} en {HISTORY_DAYS} días."
    )
    return _signal(
        RiskSignalName.NEW_COUNTERPARTY, not paid_before, NEW_COUNTERPARTY_WEIGHT, detail
    )


def _amount_spike(ctx: DecisionInput, debits: list[BeloTransaction]) -> RiskSignal:
    currency = ctx.request.amount.currency
    amounts = [t.amount.amount for t in debits if t.amount.currency == currency]
    if not amounts:
        detail = f"No hay pagos en {currency.value} en {HISTORY_DAYS} días para comparar."
        return _signal(RiskSignalName.AMOUNT_SPIKE, False, AMOUNT_SPIKE_WEIGHT, detail)
    average = (sum(amounts, Decimal(0)) / len(amounts)).quantize(AVERAGE_QUANTUM)
    ratio = ctx.request.amount.amount / average if average > 0 else SPIKE_RATIO
    average_text = f"{format_amount(average, currency)} {currency.value}"
    shown_ratio = ratio.quantize(RATIO_QUANTUM)
    if ratio >= SPIKE_RATIO:
        detail = _spike_detail(shown_ratio, average_text)
        return _signal(RiskSignalName.AMOUNT_SPIKE, True, AMOUNT_SPIKE_WEIGHT, detail)
    if ratio >= HALF_SPIKE_RATIO:
        detail = _spike_detail(shown_ratio, average_text)
        return _signal(RiskSignalName.AMOUNT_SPIKE, True, AMOUNT_SPIKE_HALF_WEIGHT, detail)
    detail = f"En línea con tu pago promedio de {HISTORY_DAYS} días, de {average_text}."
    return _signal(RiskSignalName.AMOUNT_SPIKE, False, AMOUNT_SPIKE_WEIGHT, detail)


def _velocity(ctx: DecisionInput, debits: list[BeloTransaction]) -> RiskSignal:
    since = ctx.requested_at - VELOCITY_WINDOW
    recent_count = sum(
        1
        for transaction in debits
        if transaction.executed_at >= since and not is_statement_account(transaction.account_id)
    )
    is_fast = recent_count >= VELOCITY_MAX_DEBITS
    detail = f"{recent_count} pagos en las últimas 24 horas."
    return _signal(RiskSignalName.VELOCITY, is_fast, VELOCITY_WEIGHT, detail)


def _off_hours(ctx: DecisionInput) -> RiskSignal:
    local_time = ctx.requested_at.astimezone(LOCAL_TIMEZONE)
    is_off_hours = OFF_HOURS_START <= local_time.hour < OFF_HOURS_END
    detail = (
        f"Pedido a las {local_time:%H:%M}, entre medianoche y las 6 AM."
        if is_off_hours
        else f"Pedido a las {local_time:%H:%M}, en horario normal."
    )
    return _signal(RiskSignalName.OFF_HOURS, is_off_hours, OFF_HOURS_WEIGHT, detail)


def _spike_detail(shown_ratio: Decimal, average_text: str) -> str:
    ratio_text = str(shown_ratio).replace(".", ",")
    return f"{ratio_text} veces tu pago promedio de {HISTORY_DAYS} días, de {average_text}."


def _signal(name: RiskSignalName, fired: bool, weight: Decimal, detail: str) -> RiskSignal:
    return RiskSignal(name=name, fired=fired, weight=weight, detail=detail)
