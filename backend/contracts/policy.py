from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import field_validator, model_validator

from contracts._base import ApiModel, StrictModel
from contracts.money import Currency

MONEY_QUANTUM = Decimal("0.000001")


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


class CurrencyLimits(ApiModel):
    per_operation_max: Decimal
    auto_approve_max: Decimal
    monthly_budget: Decimal

    @field_validator("per_operation_max", "auto_approve_max", "monthly_budget")
    @classmethod
    def _to_money_scale(cls, limit: Decimal) -> Decimal:
        if not limit.is_finite():
            raise ValueError("limits must be finite numbers")
        return limit.quantize(MONEY_QUANTUM)

    @model_validator(mode="after")
    def _limits_are_consistent(self) -> Self:
        limits = (self.per_operation_max, self.auto_approve_max, self.monthly_budget)
        if any(limit < 0 for limit in limits):
            raise ValueError("limits cannot be negative")
        if self.auto_approve_max > self.per_operation_max:
            raise ValueError("auto_approve_max cannot exceed per_operation_max")
        return self


class AgentPolicyUpdate(ApiModel):
    allowed_operations: frozenset[OperationKind]
    limits: dict[Currency, CurrencyLimits]
    blocked_counterparties: frozenset[str] = frozenset()


class AgentPolicy(ApiModel):
    id: UUID
    version: int
    allowed_operations: frozenset[OperationKind]
    limits: dict[Currency, CurrencyLimits]
    blocked_counterparties: frozenset[str]
    created_at: datetime


class RuleResult(ApiModel):
    rule_id: str
    name: str
    effect: RuleEffect
    reason: str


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
    },
)
