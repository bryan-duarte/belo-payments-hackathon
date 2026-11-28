from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from contracts._base import ApiModel, StrictModel
from contracts.belo import BeloTransaction
from contracts.money import Money
from contracts.policy import AgentPolicy, OperationKind, RuleEffect, RuleResult, Verdict

MONEY_DECIMAL_PLACES = 6
CONFIDENCE_QUANTUM = Decimal("0.01")


class PaymentRequest(ApiModel):
    owner_id: UUID
    run_id: UUID | None
    kind: OperationKind = OperationKind.PAYMENT
    account_id: str = Field(min_length=1)
    counterparty: str = Field(min_length=1, max_length=200)
    amount: Money
    reason: str = Field(max_length=500)
    agent_confidence: Decimal | None = None

    @model_validator(mode="after")
    def _amount_is_payable(self) -> Self:
        amount = self.amount.amount
        if not amount.is_finite() or amount <= 0:
            raise ValueError("amount must be a positive number")
        if amount.as_tuple().exponent < -MONEY_DECIMAL_PLACES:
            raise ValueError(f"amount supports at most {MONEY_DECIMAL_PLACES} decimal places")
        return self

    @field_validator("agent_confidence")
    @classmethod
    def _confidence_is_a_ratio(cls, confidence: Decimal | None) -> Decimal | None:
        if confidence is None:
            return None
        if not confidence.is_finite() or not Decimal(0) <= confidence <= Decimal(1):
            raise ValueError("confidence must be a number from 0 to 1")
        return confidence.quantize(CONFIDENCE_QUANTUM)


class DecisionInput(ApiModel):
    request: PaymentRequest
    policy: AgentPolicy
    balance: Money
    month_spent: Decimal
    day_spent: Decimal = Decimal(0)
    history: tuple[BeloTransaction, ...] = ()
    requested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    waived_effects: frozenset[RuleEffect] = frozenset()


class OperationStatus(StrEnum):
    PROPOSED = "proposed"
    PENDING_APPROVAL = "pending_approval"
    APPROVING = "approving"
    EXECUTING = "executing"
    EXECUTED = "executed"
    BLOCKED = "blocked"
    REJECTED = "rejected"


class DecisionActor(StrEnum):
    AGENT = "agent"
    HUMAN = "human"
    SYSTEM = "system"


class DecisionRecord(ApiModel):
    id: UUID
    operation_id: UUID
    actor: DecisionActor
    verdict: Verdict
    rule_results: list[RuleResult]
    explanation: str
    policy_id: UUID | None
    policy_version: int | None
    note: str | None
    created_at: datetime


class OperationRecord(ApiModel):
    id: UUID
    owner_id: UUID
    run_id: UUID | None
    request: PaymentRequest
    status: OperationStatus
    transfer_id: str | None
    decisions: list[DecisionRecord]
    created_at: datetime


class OperationDecisionNote(ApiModel):
    note: str | None = Field(default=None, max_length=500)


class DecisionDraft(StrictModel):
    actor: DecisionActor
    verdict: Verdict
    rule_results: list[RuleResult]
    explanation: str
    policy_id: UUID | None
    policy_version: int | None
    note: str | None
