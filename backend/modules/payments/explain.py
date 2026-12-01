from contracts.payments import DecisionActor, PaymentRequest
from contracts.policy import RuleEffect, RuleResult, Verdict
from core.money_format import format_money

INSUFFICIENT_FUNDS_REASON = "El saldo de la cuenta no alcanzaba para la transferencia."
UNFINISHED_OPERATION_REASON = "El servidor se detuvo antes de decidir esta transferencia."
RECOVERED_EXECUTION_REASON = "El banco lo confirmó después de reiniciar el servidor."


def explain(
    verdict: Verdict, results: list[RuleResult], request: PaymentRequest, actor: DecisionActor
) -> str:
    payment = f"{format_money(request.amount)} a {request.counterparty}"
    if verdict is Verdict.EXECUTE:
        return _executed(payment)
    failing_reasons = _reasons_with_effect(results, RuleEffect(verdict.value))
    if verdict is Verdict.REVIEW:
        return f"Revisa antes de aprobar la transferencia de {payment}: {failing_reasons}"
    return f"Se bloqueó la transferencia de {payment}: {failing_reasons}"


def explain_ready(results: list[RuleResult], request: PaymentRequest) -> str:
    payment = f"{format_money(request.amount)} a {request.counterparty}"
    return (
        f"Solicitud lista para tu aprobación: {payment} cumple tus {len(results)} reglas. "
        "Belo transfiere solo cuando la apruebes."
    )


def explain_rejection(request: PaymentRequest, note: str | None) -> str:
    rejection = f"Rechazaste transferir {format_money(request.amount)} a {request.counterparty}."
    return f"{rejection} {note}" if note else rejection


def explain_execution_failure(request: PaymentRequest, reason: str) -> str:
    return (
        f"Se bloqueó la transferencia de {format_money(request.amount)} a "
        f"{request.counterparty}: {reason}"
    )


def explain_recovered_execution(request: PaymentRequest) -> str:
    payment = f"{format_money(request.amount)} a {request.counterparty}"
    return f"Belo transfirió {payment}. {RECOVERED_EXECUTION_REASON}"


def _executed(payment: str) -> str:
    return f"Belo transfirió {payment} después de tu aprobación."


def _reasons_with_effect(results: list[RuleResult], effect: RuleEffect) -> str:
    return " ".join(result.reason for result in results if result.effect is effect)
