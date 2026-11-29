from contracts.payments import DecisionActor, PaymentRequest
from contracts.policy import RuleEffect, RuleResult, Verdict
from core.money_format import format_money

INSUFFICIENT_FUNDS_REASON = "El saldo de la cuenta no alcanzaba cuando se hizo el pago."
UNFINISHED_OPERATION_REASON = "El servidor se detuvo antes de decidir este pago."
RECOVERED_EXECUTION_REASON = "El banco lo confirmó después de reiniciar el servidor."


def explain(
    verdict: Verdict, results: list[RuleResult], request: PaymentRequest, actor: DecisionActor
) -> str:
    payment = f"{format_money(request.amount)} a {request.counterparty}"
    if verdict is Verdict.EXECUTE:
        return _executed(payment, results, actor)
    failing_reasons = _reasons_with_effect(results, RuleEffect(verdict.value))
    if verdict is Verdict.REVIEW:
        return f"Esperando tu aprobación para pagar {payment}: {failing_reasons}"
    return f"Se bloqueó el pago de {payment}: {failing_reasons}"


def explain_rejection(request: PaymentRequest, note: str | None) -> str:
    rejection = f"Rechazaste pagar {format_money(request.amount)} a {request.counterparty}."
    return f"{rejection} {note}" if note else rejection


def explain_execution_failure(request: PaymentRequest, reason: str) -> str:
    return (
        f"Se bloqueó el pago de {format_money(request.amount)} a {request.counterparty}: {reason}"
    )


def explain_recovered_execution(request: PaymentRequest) -> str:
    payment = f"{format_money(request.amount)} a {request.counterparty}"
    return f"Pagaste {payment}. {RECOVERED_EXECUTION_REASON}"


def _executed(payment: str, results: list[RuleResult], actor: DecisionActor) -> str:
    if actor is DecisionActor.HUMAN:
        return f"Pagaste {payment} después de tu aprobación."
    auto_approve = next((result for result in results if result.name == "auto_approve_limit"), None)
    why = auto_approve.reason if auto_approve else f"Pasó las {len(results)} reglas."
    return f"Pagaste {payment}: {why[0].lower()}{why[1:]}"


def _reasons_with_effect(results: list[RuleResult], effect: RuleEffect) -> str:
    return " ".join(result.reason for result in results if result.effect is effect)
