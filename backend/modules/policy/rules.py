from collections.abc import Callable
from decimal import Decimal

from contracts.payments import DecisionInput
from contracts.policy import (
    CounterpartyLimit,
    CurrencyLimits,
    RuleEffect,
    RuleEvaluation,
    RuleResult,
    Verdict,
)
from core.logging_config import get_logger
from core.money_format import format_amount, format_money
from modules.policy.risk import assess, normalize_counterparty

logger = get_logger(__name__)

Rule = Callable[[DecisionInput], RuleResult]


def operation_allowed(ctx: DecisionInput) -> RuleResult:
    allowed = ctx.request.kind in ctx.policy.allowed_operations
    return _result(
        operation_allowed,
        passed=allowed,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"The agent may make a {ctx.request.kind}.",
        fail_reason=f"The agent may not make a {ctx.request.kind}.",
    )


def currency_configured(ctx: DecisionInput) -> RuleResult:
    currency = ctx.request.amount.currency
    return _result(
        currency_configured,
        passed=currency in ctx.policy.limits,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"You set limits for {currency}.",
        fail_reason=f"You have not set limits for {currency}.",
    )


def counterparty_not_blocked(ctx: DecisionInput) -> RuleResult:
    counterparty = ctx.request.counterparty
    is_blocked = normalize_counterparty(counterparty) in ctx.policy.blocked_counterparties
    return _result(
        counterparty_not_blocked,
        passed=not is_blocked,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"{counterparty} is not on your blocked list.",
        fail_reason=f"{counterparty} is on your blocked list.",
    )


def hard_cap(ctx: DecisionInput) -> RuleResult:
    cap = _limits(ctx).per_operation_max
    return _result(
        hard_cap,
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
        sufficient_balance,
        passed=has_funds,
        failing_effect=RuleEffect.BLOCK,
        pass_reason=f"The account has {format_money(ctx.balance)} available.",
        fail_reason=fail_reason,
    )


def auto_approve_limit(ctx: DecisionInput) -> RuleResult:
    limit = _limits(ctx).auto_approve_max
    return _result(
        auto_approve_limit,
        passed=ctx.request.amount.amount <= limit,
        failing_effect=RuleEffect.REVIEW,
        pass_reason=f"Within your {_with_currency(ctx, limit)} auto-approve limit.",
        fail_reason=f"Over your {_with_currency(ctx, limit)} auto-approve limit.",
    )


def monthly_budget(ctx: DecisionInput) -> RuleResult:
    budget = _limits(ctx).monthly_budget
    spent_after = ctx.month_spent + ctx.request.amount.amount
    return _result(
        monthly_budget,
        passed=spent_after <= budget,
        failing_effect=RuleEffect.REVIEW,
        pass_reason=f"Leaves {_with_currency(ctx, budget - spent_after)} of your monthly budget.",
        fail_reason=f"Exceeds your monthly budget of {_with_currency(ctx, budget)}.",
    )


def daily_limit(ctx: DecisionInput) -> RuleResult:
    daily_max = _limits(ctx).daily_max
    if daily_max is None:
        return _result(
            daily_limit,
            passed=True,
            failing_effect=RuleEffect.REVIEW,
            pass_reason=f"You set no daily limit for {ctx.request.amount.currency.value}.",
            fail_reason="",
        )
    spent_after = ctx.day_spent + ctx.request.amount.amount
    return _result(
        daily_limit,
        passed=spent_after <= daily_max,
        failing_effect=RuleEffect.REVIEW,
        pass_reason=f"Leaves {_with_currency(ctx, daily_max - spent_after)} of your daily limit.",
        fail_reason=f"Exceeds your daily limit of {_with_currency(ctx, daily_max)}.",
    )


def counterparty_limit(ctx: DecisionInput) -> RuleResult:
    counterparty = ctx.request.counterparty
    cap = _counterparty_cap(ctx)
    if cap is None:
        return _result(
            counterparty_limit,
            passed=True,
            failing_effect=RuleEffect.REVIEW,
            pass_reason=f"You set no limit for {counterparty}.",
            fail_reason="",
        )
    cap_text = _with_currency(ctx, cap.max_amount)
    return _result(
        counterparty_limit,
        passed=ctx.request.amount.amount <= cap.max_amount,
        failing_effect=RuleEffect.REVIEW,
        pass_reason=f"Within your {cap_text} limit for {counterparty}.",
        fail_reason=f"Over your {cap_text} limit for {counterparty}.",
    )


def risk_score(ctx: DecisionInput) -> RuleResult:
    score, signals = assess(ctx)
    threshold = ctx.policy.risk.review_threshold
    fired = [signal.detail for signal in signals if signal.fired]
    why = " ".join(fired) if fired else "No risk signal fired."
    passed = score < threshold
    comparison = "below" if passed else "at or above"
    reason = f"Risk {score:.2f} is {comparison} your {threshold:.2f} threshold. {why}"
    return RuleResult(
        rule_id=RULE_IDS[risk_score],
        name=risk_score.__name__,
        effect=RuleEffect.PASS if passed else RuleEffect.REVIEW,
        reason=reason,
        score=score,
        signals=signals,
    )


def agent_confidence(ctx: DecisionInput) -> RuleResult:
    confidence = ctx.request.agent_confidence
    floor = ctx.policy.risk.min_agent_confidence
    if confidence is None:
        return _result(
            agent_confidence,
            passed=True,
            failing_effect=RuleEffect.REVIEW,
            pass_reason="No agent confidence to check.",
            fail_reason="",
        )
    return _result(
        agent_confidence,
        passed=confidence >= floor,
        failing_effect=RuleEffect.REVIEW,
        pass_reason=f"The agent is {confidence:.0%} sure, at or above your {floor:.0%} minimum.",
        fail_reason=f"The agent is only {confidence:.0%} sure, below your {floor:.0%} minimum.",
    )


RULE_IDS: dict[Rule, str] = {
    operation_allowed: "P01",
    currency_configured: "P02",
    counterparty_not_blocked: "P03",
    hard_cap: "P04",
    sufficient_balance: "P05",
    auto_approve_limit: "P06",
    monthly_budget: "P07",
    daily_limit: "P08",
    counterparty_limit: "P09",
    risk_score: "P10",
    agent_confidence: "P11",
}
RULES: tuple[Rule, ...] = tuple(RULE_IDS)
RULES_NEEDING_CURRENCY_LIMITS: frozenset[Rule] = frozenset(
    {hard_cap, auto_approve_limit, monthly_budget, daily_limit}
)
WAIVABLE_RULE_IDS = frozenset(
    RULE_IDS[rule]
    for rule in (
        auto_approve_limit,
        monthly_budget,
        daily_limit,
        counterparty_limit,
        risk_score,
        agent_confidence,
    )
)


def decide(ctx: DecisionInput) -> RuleEvaluation:
    rule_results = [_run_safely(rule, ctx) for rule in _applicable(ctx)]
    enforced_results = [result for result in rule_results if not _is_waived(result, ctx)]
    if any(result.effect is RuleEffect.BLOCK for result in enforced_results):
        return RuleEvaluation(verdict=Verdict.BLOCK, results=rule_results)
    if any(result.effect is RuleEffect.REVIEW for result in enforced_results):
        return RuleEvaluation(verdict=Verdict.REVIEW, results=rule_results)
    return RuleEvaluation(verdict=Verdict.EXECUTE, results=rule_results)


def _is_waived(result: RuleResult, ctx: DecisionInput) -> bool:
    return result.effect in ctx.waived_effects and result.rule_id in WAIVABLE_RULE_IDS


def _applicable(ctx: DecisionInput) -> tuple[Rule, ...]:
    has_currency_limits = ctx.request.amount.currency in ctx.policy.limits
    if has_currency_limits:
        return RULES
    return tuple(rule for rule in RULES if rule not in RULES_NEEDING_CURRENCY_LIMITS)


def _run_safely(rule: Rule, ctx: DecisionInput) -> RuleResult:
    try:
        return rule(ctx)
    except Exception:
        logger.exception("policy_rule_crashed", rule_id=RULE_IDS[rule])
        return RuleResult(
            rule_id=RULE_IDS[rule],
            name=rule.__name__,
            effect=RuleEffect.REVIEW,
            reason="This rule could not be checked, so a person must review the payment.",
        )


def _counterparty_cap(ctx: DecisionInput) -> CounterpartyLimit | None:
    counterparty = normalize_counterparty(ctx.request.counterparty)
    return next(
        (
            cap
            for cap in ctx.policy.counterparty_limits
            if normalize_counterparty(cap.counterparty) == counterparty
            and cap.currency == ctx.request.amount.currency
        ),
        None,
    )


def _limits(ctx: DecisionInput) -> CurrencyLimits:
    return ctx.policy.limits[ctx.request.amount.currency]


def _with_currency(ctx: DecisionInput, amount: Decimal) -> str:
    return f"{format_amount(amount)} {ctx.request.amount.currency.value}"


def _result(
    rule: Rule,
    *,
    passed: bool,
    failing_effect: RuleEffect,
    pass_reason: str,
    fail_reason: str,
) -> RuleResult:
    return RuleResult(
        rule_id=RULE_IDS[rule],
        name=rule.__name__,
        effect=RuleEffect.PASS if passed else failing_effect,
        reason=pass_reason if passed else fail_reason,
    )
