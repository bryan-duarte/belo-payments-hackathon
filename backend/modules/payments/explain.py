from contracts.payments import DecisionActor, PaymentRequest
from contracts.policy import RuleEffect, RuleResult, Verdict
from core.money_format import format_money

INSUFFICIENT_FUNDS_REASON = "The account balance was too low when the payment ran."
UNFINISHED_OPERATION_REASON = "The server stopped before this payment was decided."
RECOVERED_EXECUTION_REASON = "The bank confirmed it after a server restart."


def explain(
    verdict: Verdict, results: list[RuleResult], request: PaymentRequest, actor: DecisionActor
) -> str:
    payment = f"{format_money(request.amount)} to {request.counterparty}"
    if verdict is Verdict.EXECUTE:
        return _executed(payment, results, actor)
    failing_reasons = _reasons_with_effect(results, RuleEffect(verdict.value))
    if verdict is Verdict.REVIEW:
        return f"Waiting for your approval to pay {payment}: {failing_reasons}"
    return f"Blocked paying {payment}: {failing_reasons}"


def explain_rejection(request: PaymentRequest, note: str | None) -> str:
    rejection = f"You rejected paying {format_money(request.amount)} to {request.counterparty}."
    return f"{rejection} {note}" if note else rejection


def explain_execution_failure(request: PaymentRequest, reason: str) -> str:
    return f"Blocked paying {format_money(request.amount)} to {request.counterparty}: {reason}"


def explain_recovered_execution(request: PaymentRequest) -> str:
    payment = f"{format_money(request.amount)} to {request.counterparty}"
    return f"Paid {payment}. {RECOVERED_EXECUTION_REASON}"


def _executed(payment: str, results: list[RuleResult], actor: DecisionActor) -> str:
    if actor is DecisionActor.HUMAN:
        return f"Paid {payment} after your approval."
    auto_approve = next((result for result in results if result.name == "auto_approve_limit"), None)
    why = auto_approve.reason if auto_approve else f"It passed all {len(results)} rules."
    return f"Paid {payment}: {why[0].lower()}{why[1:]}"


def _reasons_with_effect(results: list[RuleResult], effect: RuleEffect) -> str:
    return " ".join(result.reason for result in results if result.effect is effect)
