from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from contracts._base import ApiModel, StrictModel
from contracts.money import Currency

MONEY_QUANTUM = Decimal("0.000001")
RATIO_QUANTUM = Decimal("0.01")
DEFAULT_REVIEW_THRESHOLD = Decimal("0.60")
DEFAULT_MIN_AGENT_CONFIDENCE = Decimal("0.70")


class OperationKind(StrEnum):
    PAYMENT = "payment"


class Verdict(StrEnum):
    EXECUTE = "execute"
    REVIEW = "review"
    BLOCK = "block"


class RuleEffect(StrEnum):
    PASS = "pass"
    REVIEW = "review"
    BLOCK = "block"


def _to_money_scale(limit: Decimal) -> Decimal:
    if not limit.is_finite():
        raise ValueError("limits must be finite numbers")
    if limit < 0:
        raise ValueError("limits cannot be negative")
    return limit.quantize(MONEY_QUANTUM)


def _to_ratio(ratio: Decimal) -> Decimal:
    if not ratio.is_finite() or not Decimal(0) <= ratio <= Decimal(1):
        raise ValueError("must be a number from 0 to 1")
    return ratio.quantize(RATIO_QUANTUM)


class CurrencyLimits(ApiModel):
    per_operation_max: Decimal
    auto_approve_max: Decimal
    monthly_budget: Decimal
    daily_max: Decimal | None = None

    @field_validator("per_operation_max", "auto_approve_max", "monthly_budget", "daily_max")
    @classmethod
    def _limit_to_money_scale(cls, limit: Decimal | None) -> Decimal | None:
        return None if limit is None else _to_money_scale(limit)

    @model_validator(mode="after")
    def _limits_are_consistent(self) -> Self:
        if self.auto_approve_max > self.per_operation_max:
            raise ValueError("auto_approve_max cannot exceed per_operation_max")
        return self


class CounterpartyLimit(ApiModel):
    counterparty: str = Field(min_length=1, max_length=200)
    currency: Currency
    max_amount: Decimal

    @field_validator("max_amount")
    @classmethod
    def _cap_to_money_scale(cls, max_amount: Decimal) -> Decimal:
        return _to_money_scale(max_amount)


class RiskSettings(ApiModel):
    review_threshold: Decimal = DEFAULT_REVIEW_THRESHOLD
    min_agent_confidence: Decimal = DEFAULT_MIN_AGENT_CONFIDENCE

    @field_validator("review_threshold", "min_agent_confidence")
    @classmethod
    def _within_unit_range(cls, ratio: Decimal) -> Decimal:
        return _to_ratio(ratio)


class AgentPolicyUpdate(ApiModel):
    allowed_operations: frozenset[OperationKind]
    limits: dict[Currency, CurrencyLimits]
    blocked_counterparties: frozenset[str] = frozenset()
    counterparty_limits: tuple[CounterpartyLimit, ...] = ()
    risk: RiskSettings = RiskSettings()


class AgentPolicy(ApiModel):
    id: UUID
    version: int
    allowed_operations: frozenset[OperationKind]
    limits: dict[Currency, CurrencyLimits]
    blocked_counterparties: frozenset[str]
    counterparty_limits: tuple[CounterpartyLimit, ...] = ()
    risk: RiskSettings = RiskSettings()
    created_at: datetime


class RiskSignalName(StrEnum):
    NEW_COUNTERPARTY = "new_counterparty"
    AMOUNT_SPIKE = "amount_spike"
    VELOCITY = "velocity"
    OFF_HOURS = "off_hours"


class RiskSignal(ApiModel):
    name: RiskSignalName
    fired: bool
    weight: Decimal
    detail: str


class RuleResult(ApiModel):
    rule_id: str
    name: str
    effect: RuleEffect
    reason: str
    score: Decimal | None = None
    signals: tuple[RiskSignal, ...] = ()


class RuleEvaluation(StrictModel):
    verdict: Verdict
    results: list[RuleResult]


DEFAULT_POLICY = AgentPolicyUpdate(
    allowed_operations=frozenset({OperationKind.PAYMENT}),
    limits={
        Currency.USD: CurrencyLimits(
            per_operation_max=Decimal("200"),
            auto_approve_max=Decimal("50"),
            monthly_budget=Decimal("150"),
        ),
        Currency.ARS: CurrencyLimits(
            per_operation_max=Decimal("200000"),
            auto_approve_max=Decimal("50000"),
            monthly_budget=Decimal("150000"),
        ),
        Currency.CLP: CurrencyLimits(
            per_operation_max=Decimal("800000"),
            auto_approve_max=Decimal("50000"),
            monthly_budget=Decimal("1000000"),
        ),
    },
)
