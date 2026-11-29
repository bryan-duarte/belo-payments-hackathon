from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from contracts.belo import BeloTransaction, TransactionDirection
from contracts.money import Currency, Money
from contracts.payments import DecisionActor, DecisionInput, PaymentRequest
from contracts.policy import (
    DEFAULT_POLICY,
    AgentPolicy,
    CounterpartyLimit,
    CurrencyLimits,
    RiskSettings,
    RiskSignalName,
    RuleEffect,
    RuleResult,
    Verdict,
)
from modules.payments.explain import explain
from modules.policy.rules import decide

USD_BALANCE = Money(amount=Decimal("1000"), currency=Currency.USD)
# 15:00 in Buenos Aires (UTC-3): normal hours.
AFTERNOON = datetime(2026, 11, 18, 18, 0, tzinfo=UTC)
# 03:00 in Buenos Aires.
NIGHT = datetime(2026, 11, 18, 6, 0, tzinfo=UTC)


def _debit(
    counterparty: str,
    amount: str,
    days_ago: float,
    at: datetime = AFTERNOON,
    account_id: str = "usd-main",
):
    return BeloTransaction(
        transaction_id=str(uuid4()),
        account_id=account_id,
        counterparty=counterparty,
        direction=TransactionDirection.DEBIT,
        amount=Money(amount=Decimal(amount), currency=Currency.USD),
        category=None,
        balance_after=Decimal("500"),
        executed_at=at - timedelta(days=days_ago),
    )


HISTORY = (
    _debit("Netflix", "15", 20),
    _debit("Spotify", "12", 18),
    _debit("Amazon Web Services", "21", 10),
)  # average 16 USD


def _policy(
    *,
    limits: dict[Currency, CurrencyLimits] | None = None,
    counterparty_limits: tuple[CounterpartyLimit, ...] = (),
    risk: RiskSettings | None = None,
) -> AgentPolicy:
    return AgentPolicy(
        id=uuid4(),
        version=1,
        allowed_operations=DEFAULT_POLICY.allowed_operations,
        limits=limits or DEFAULT_POLICY.limits,
        blocked_counterparties=frozenset(),
        counterparty_limits=counterparty_limits,
        risk=risk or RiskSettings(),
        created_at=AFTERNOON,
    )


def _input(
    amount: str,
    counterparty: str = "Netflix",
    *,
    confidence: str | None = "0.95",
    history: tuple[BeloTransaction, ...] = HISTORY,
    requested_at: datetime = AFTERNOON,
    day_spent: str = "0",
    policy: AgentPolicy | None = None,
    waived: frozenset[RuleEffect] = frozenset(),
) -> DecisionInput:
    request = PaymentRequest(
        owner_id=uuid4(),
        run_id=None,
        account_id="usd-main",
        counterparty=counterparty,
        amount=Money(amount=Decimal(amount), currency=Currency.USD),
        reason="test",
        agent_confidence=Decimal(confidence) if confidence is not None else None,
    )
    return DecisionInput(
        request=request,
        policy=policy or _policy(),
        balance=USD_BALANCE,
        month_spent=Decimal(0),
        day_spent=Decimal(day_spent),
        history=history,
        requested_at=requested_at,
        waived_effects=waived,
    )


def _rule(decision_input: DecisionInput, rule_id: str) -> RuleResult:
    return next(r for r in decide(decision_input).results if r.rule_id == rule_id)


def _fired(result: RuleResult) -> set[RiskSignalName]:
    return {signal.name for signal in result.signals if signal.fired}


def test_known_counterparty_with_usual_amount_scores_zero() -> None:
    risk = _rule(_input("16"), "P10")
    assert risk.effect is RuleEffect.PASS
    assert risk.score == Decimal("0.00")
    assert len(risk.signals) == 4
    assert decide(_input("16")).verdict is Verdict.EXECUTE


def test_new_counterparty_alone_stays_below_the_threshold() -> None:
    risk = _rule(_input("16", "Corner Bakery"), "P10")
    assert risk.effect is RuleEffect.PASS
    assert risk.score == Decimal("0.35")
    assert _fired(risk) == {RiskSignalName.NEW_COUNTERPARTY}


def test_new_counterparty_with_a_spike_asks_for_review() -> None:
    decision_input = _input("50", "QPX*DIGITAL SVCS 7781")
    risk = _rule(decision_input, "P10")
    assert risk.effect is RuleEffect.REVIEW
    assert risk.score == Decimal("0.65")
    assert _fired(risk) == {RiskSignalName.NEW_COUNTERPARTY, RiskSignalName.AMOUNT_SPIKE}
    evaluation = decide(decision_input)
    assert evaluation.verdict is Verdict.REVIEW
    explanation = explain(
        evaluation.verdict, evaluation.results, decision_input.request, DecisionActor.AGENT
    )
    assert "El riesgo 0.65 está igual o sobre tu umbral de 0.60" in explanation
    assert "Primer pago a QPX*DIGITAL SVCS 7781" in explanation
    assert "3,1 veces tu pago promedio de 30 días, de 16,00 USD." in explanation


def test_double_the_average_counts_half() -> None:
    risk = _rule(_input("35"), "P10")
    assert risk.score == Decimal("0.15")
    assert _fired(risk) == {RiskSignalName.AMOUNT_SPIKE}


def test_off_hours_and_velocity_add_up() -> None:
    burst = (*HISTORY, *(_debit("Spotify", "5", 0.1, NIGHT) for _ in range(3)))
    risk = _rule(_input("10", "Spotify", history=burst, requested_at=NIGHT), "P10")
    assert _fired(risk) == {RiskSignalName.VELOCITY, RiskSignalName.OFF_HOURS}
    assert risk.score == Decimal("0.35")


def test_card_statement_rows_do_not_count_for_velocity() -> None:
    card_day = tuple(_debit("Spotify", "5", 0.1, account_id="stmt:galicia:4321") for _ in range(3))
    risk = _rule(_input("10", "Spotify", history=(*HISTORY, *card_day)), "P10")
    assert RiskSignalName.VELOCITY not in _fired(risk)


def test_user_threshold_controls_the_verdict() -> None:
    strict = _policy(risk=RiskSettings(review_threshold=Decimal("0.3")))
    decision_input = _input("16", "Corner Bakery", policy=strict)
    assert decide(decision_input).verdict is Verdict.REVIEW


def test_history_older_than_30_days_is_ignored() -> None:
    old = (_debit("Corner Bakery", "16", 45),)
    risk = _rule(_input("16", "Corner Bakery", history=old), "P10")
    assert RiskSignalName.NEW_COUNTERPARTY in _fired(risk)


def test_low_agent_confidence_asks_for_review() -> None:
    decision_input = _input("16", confidence="0.4")
    result = _rule(decision_input, "P11")
    assert result.effect is RuleEffect.REVIEW
    assert "solo 40% de confianza" in result.reason
    assert decide(decision_input).verdict is Verdict.REVIEW


def test_missing_confidence_skips_the_check() -> None:
    assert _rule(_input("16", confidence=None), "P11").effect is RuleEffect.PASS


def test_daily_limit_reviews_when_exceeded() -> None:
    limits = {
        Currency.USD: CurrencyLimits(
            per_operation_max=Decimal("200"),
            auto_approve_max=Decimal("50"),
            monthly_budget=Decimal("500"),
            daily_max=Decimal("30"),
        )
    }
    decision_input = _input("16", day_spent="20", policy=_policy(limits=limits))
    result = _rule(decision_input, "P08")
    assert result.effect is RuleEffect.REVIEW
    assert result.reason == "Supera tu límite diario de 30,00 USD."


def test_counterparty_cap_matches_names_loosely() -> None:
    cap = CounterpartyLimit(
        counterparty="  netflix ", currency=Currency.USD, max_amount=Decimal(10)
    )
    decision_input = _input("16", policy=_policy(counterparty_limits=(cap,)))
    result = _rule(decision_input, "P09")
    assert result.effect is RuleEffect.REVIEW
    assert "límite de 10,00 USD para Netflix" in result.reason


def test_approval_waives_every_new_review_rule() -> None:
    cap = CounterpartyLimit(counterparty="QPX", currency=Currency.USD, max_amount=Decimal(10))
    decision_input = _input(
        "49",
        "QPX",
        confidence="0.2",
        policy=_policy(counterparty_limits=(cap,)),
        waived=frozenset({RuleEffect.REVIEW}),
    )
    assert decide(decision_input).verdict is Verdict.EXECUTE


def test_risk_settings_reject_out_of_range_values() -> None:
    try:
        RiskSettings(review_threshold=Decimal("1.5"))
    except ValueError:
        return
    raise AssertionError("expected a validation error")
