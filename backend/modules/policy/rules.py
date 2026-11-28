from collections.abc import Callable
from decimal import Decimal

from contracts.payments import DecisionInput
from contracts.policy import CurrencyLimits, RuleEffect, RuleEvaluation, RuleResult, Verdict
from core.logging_config import get_logger
from core.money_format import format_amount, format_money

logger = get_logger(__name__)

Rule = Callable[[DecisionInput], RuleResult]


def normalize_counterparty(counterparty: str) -> str:
    return " ".join(counterparty.split()).casefold()


def operation_allowed(ctx: DecisionInput) -> RuleResult:
    allowed = ctx.request.kind in ctx.policy.allowed_operations
    return _result(
        "P01",
        "operation_allowed",
        passed=allowed,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"The agent may make a {ctx.request.kind}.",
        fail_reason=f"The agent may not make a {ctx.request.kind}.",
    )


def currency_configured(ctx: DecisionInput) -> RuleResult:
    currency = ctx.request.amount.currency
    return _result(
        "P02",
        "currency_configured",
        passed=currency in ctx.policy.limits,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"You set limits for {currency}.",
        fail_reason=f"You have not set limits for {currency}.",
    )


def counterparty_not_blocked(ctx: DecisionInput) -> RuleResult:
    counterparty = ctx.request.counterparty
    is_blocked = normalize_counterparty(counterparty) in ctx.policy.blocked_counterparties
    return _result(
        "P03",
        "counterparty_not_blocked",
        passed=not is_blocked,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"{counterparty} is not on your blocked list.",
        fail_reason=f"{counterparty} is on your blocked list.",
    )


def hard_cap(ctx: DecisionInput) -> RuleResult:
    cap = _limits(ctx).per_operation_max
    return _result(
        "P04",
        "hard_cap",
        passed=ctx.request.amount.amount <= cap,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"Within the {_with_currency(ctx, cap)} cap per payment.",
        fail_reason=f"Over the {_with_currency(ctx, cap)} cap per payment.",
    )


def sufficient_balance(ctx: DecisionInput) -> RuleResult:
    same_currency = ctx.balance.currency == ctx.request.amount.currency
    has_funds = same_currency and ctx.balance.amount >= ctx.request.amount.amount
    fail_reason = (
        f"The account has {format_money(ctx.balance)}, not enough for this payment."
        if same_currency
        else f"The account holds {ctx.balance.currency}, not {ctx.request.amount.currency}."
    )
    return _result(
        "P05",
        "sufficient_balance",
        passed=has_funds,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"The account has {format_money(ctx.balance)} available.",
        fail_reason=fail_reason,
    )


def auto_approve_limit(ctx: DecisionInput) -> RuleResult:
    limit = _limits(ctx).auto_approve_max
    return _result(
        "P06",
        "auto_approve_limit",
        passed=ctx.request.amount.amount <= limit,
        failing_effect=RuleEffect.REVIEW,
        pass_reason=f"Within your {_with_currency(ctx, limit)} auto-approve limit.",
        fail_reason=f"Over your {_with_currency(ctx, limit)} auto-approve limit.",
    )


def monthly_budget(ctx: DecisionInput) -> RuleResult:
    budget = _limits(ctx).monthly_budget
    spent_after = ctx.month_spent + ctx.request.amount.amount
    return _result(
        "P07",
        "monthly_budget",
        passed=spent_after <= budget,
        failing_effect=RuleEffect.REVIEW,
        pass_reason=f"Leaves {_with_currency(ctx, budget - spent_after)} of your monthly budget.",
        fail_reason=f"Exceeds your monthly budget of {_with_currency(ctx, budget)}.",
    )


RULES: tuple[Rule, ...] = (
    operation_allowed,
    currency_configured,
    counterparty_not_blocked,
    hard_cap,
    sufficient_balance,
    auto_approve_limit,
    monthly_budget,
)
RULES_NEEDING_CURRENCY_LIMITS: frozenset[Rule] = frozenset(
    {hard_cap, auto_approve_limit, monthly_budget}
)
WAIVABLE_RULE_IDS = frozenset({"P06", "P07"})
RULE_IDS: dict[Rule, tuple[str, str]] = {
    operation_allowed: ("P01", "operation_allowed"),
    currency_configured: ("P02", "currency_configured"),
    counterparty_not_blocked: ("P03", "counterparty_not_blocked"),
    hard_cap: ("P04", "hard_cap"),
    sufficient_balance: ("P05", "sufficient_balance"),
    auto_approve_limit: ("P06", "auto_approve_limit"),
    monthly_budget: ("P07", "monthly_budget"),
}


def decide(ctx: DecisionInput) -> RuleEvaluation:
    results = [_safe(rule, ctx) for rule in _applicable(ctx)]
    effective = [result for result in results if not _is_waived(result, ctx)]
    if any(result.effect is RuleEffect.BLOCK for result in effective):
        return RuleEvaluation(verdict=Verdict.BLOCK, results=results)
    if any(result.effect is RuleEffect.REVIEW for result in effective):
        return RuleEvaluation(verdict=Verdict.REVIEW, results=results)
    return RuleEvaluation(verdict=Verdict.EXECUTE, results=results)


def _is_waived(result: RuleResult, ctx: DecisionInput) -> bool:
    return result.effect in ctx.waived_effects and result.rule_id in WAIVABLE_RULE_IDS


def _applicable(ctx: DecisionInput) -> tuple[Rule, ...]:
    has_currency_limits = ctx.request.amount.currency in ctx.policy.limits
    if has_currency_limits:
        return RULES
    return tuple(rule for rule in RULES if rule not in RULES_NEEDING_CURRENCY_LIMITS)


def _safe(rule: Rule, ctx: DecisionInput) -> RuleResult:
    try:
        return rule(ctx)
    except Exception:
        rule_id, name = RULE_IDS[rule]
        logger.exception("policy_rule_crashed", rule_id=rule_id)
        return RuleResult(
            rule_id=rule_id,
            name=name,
            effect=RuleEffect.REVIEW,
            reason="This rule could not be checked, so a person must review the payment.",
        )


def _limits(ctx: DecisionInput) -> CurrencyLimits:
    return ctx.policy.limits[ctx.request.amount.currency]


def _with_currency(ctx: DecisionInput, amount: Decimal) -> str:
    return f"{format_amount(amount)} {ctx.request.amount.currency.value}"


def _result(
    rule_id: str,
    name: str,
    *,
    passed: bool,
    failing_effect: RuleEffect,
    pass_reason: str,
    fail_reason: str,
) -> RuleResult:
    return RuleResult(
        rule_id=rule_id,
        name=name,
        effect=RuleEffect.PASS if passed else failing_effect,
        reason=pass_reason if passed else fail_reason,
    )
