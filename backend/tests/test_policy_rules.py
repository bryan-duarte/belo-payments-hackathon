from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from contracts.money import Currency, Money
from contracts.payments import DecisionInput, PaymentRequest
from contracts.policy import DEFAULT_POLICY, AgentPolicy, RuleEffect, Verdict
from modules.policy.rules import decide

USD_BALANCE = Money(amount=Decimal("300"), currency=Currency.USD)
CLP_BALANCE = Money(amount=Decimal("1200000"), currency=Currency.CLP)


def _policy(blocked: frozenset[str] = frozenset()) -> AgentPolicy:
    return AgentPolicy(
        id=uuid4(),
        version=1,
        allowed_operations=DEFAULT_POLICY.allowed_operations,
        limits=DEFAULT_POLICY.limits,
        blocked_counterparties=blocked,
        created_at=datetime.now(UTC),
    )


def _input(
    amount: str,
    currency: Currency = Currency.USD,
    month_spent: str = "0",
    counterparty: str = "Netflix",
    blocked: frozenset[str] = frozenset(),
    waived: frozenset[RuleEffect] = frozenset(),
    balance: Money = USD_BALANCE,
) -> DecisionInput:
    request = PaymentRequest(
        owner_id=uuid4(),
        run_id=None,
        account_id="usd-main",
        counterparty=counterparty,
        amount=Money(amount=Decimal(amount), currency=currency),
        reason="test",
    )
    return DecisionInput(
        request=request,
        policy=_policy(blocked),
        balance=balance,
        month_spent=Decimal(month_spent),
        waived_effects=waived,
    )


def _failing_rule_ids(decision_input: DecisionInput) -> list[str]:
    return [
        result.rule_id
        for result in decide(decision_input).results
        if result.effect is not RuleEffect.PASS
    ]


def test_small_payment_executes() -> None:
    assert decide(_input("40")).verdict is Verdict.EXECUTE


def test_over_hard_cap_blocks_from_p04() -> None:
    decision_input = _input("500")
    assert decide(decision_input).verdict is Verdict.BLOCK
    assert "P04" in _failing_rule_ids(decision_input)


def test_over_auto_approve_limit_reviews_from_p06() -> None:
    decision_input = _input("60")
    assert decide(decision_input).verdict is Verdict.REVIEW
    assert _failing_rule_ids(decision_input) == ["P06"]


def test_over_monthly_budget_reviews_from_p07() -> None:
    decision_input = _input("40", month_spent="120")
    assert decide(decision_input).verdict is Verdict.REVIEW
    assert _failing_rule_ids(decision_input) == ["P07"]


def test_a_chilean_utility_bill_executes_under_the_default_policy() -> None:
    decision_input = _input("38500", Currency.CLP, counterparty="Enel", balance=CLP_BALANCE)
    assert decide(decision_input).verdict is Verdict.EXECUTE


def test_a_chilean_rent_payment_needs_review_under_the_default_policy() -> None:
    decision_input = _input(
        "680000", Currency.CLP, counterparty="Arriendo depto Providencia", balance=CLP_BALANCE
    )
    assert decide(decision_input).verdict is Verdict.REVIEW
    assert _failing_rule_ids(decision_input) == ["P06"]


def test_unconfigured_currency_blocks_and_skips_limit_rules() -> None:
    usdc_balance = Money(amount=Decimal("150"), currency=Currency.USDC)
    evaluation = decide(_input("10", currency=Currency.USDC, balance=usdc_balance))
    assert evaluation.verdict is Verdict.BLOCK
    assert {result.rule_id for result in evaluation.results} == {
        "P01",
        "P02",
        "P03",
        "P05",
        "P09",
        "P10",
        "P11",
    }


def test_blocked_counterparty_blocks_case_insensitively() -> None:
    decision_input = _input("10", counterparty="  NetFlix ", blocked=frozenset({"netflix"}))
    assert _failing_rule_ids(decision_input) == ["P03"]


def test_insufficient_balance_blocks_from_p05() -> None:
    low_balance = Money(amount=Decimal("20"), currency=Currency.USD)
    assert _failing_rule_ids(_input("40", balance=low_balance)) == ["P05"]


def test_human_approval_waives_review_but_never_block() -> None:
    review_waived = frozenset({RuleEffect.REVIEW})
    assert decide(_input("60", waived=review_waived)).verdict is Verdict.EXECUTE
    assert decide(_input("500", waived=review_waived)).verdict is Verdict.BLOCK


def test_human_approval_never_waives_a_crashed_safety_rule() -> None:
    decision_input = _input("60", waived=frozenset({RuleEffect.REVIEW}))
    crashing_policy = decision_input.policy.model_copy(update={"limits": {Currency.USD: None}})
    crashing_input = decision_input.model_copy(update={"policy": crashing_policy})
    evaluation = decide(crashing_input)
    assert evaluation.verdict is Verdict.REVIEW
