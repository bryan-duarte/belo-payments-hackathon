from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from contracts._base import ApiModel
from contracts.money import Money
from contracts.policy import AgentPolicy, OperationKind, RuleEffect

MONEY_DECIMAL_PLACES = 6


class PaymentRequest(ApiModel):
    owner_id: UUID
    run_id: UUID | None
    kind: OperationKind = OperationKind.PAYMENT
    account_id: str = Field(min_length=1)
    counterparty: str = Field(min_length=1, max_length=200)
    amount: Money
    reason: str = Field(max_length=500)

    @model_validator(mode="after")
    def _amount_is_payable(self) -> Self:
        amount = self.amount.amount
        if not amount.is_finite() or amount <= 0:
            raise ValueError("amount must be a positive number")
        if amount.as_tuple().exponent < -MONEY_DECIMAL_PLACES:
            raise ValueError(f"amount supports at most {MONEY_DECIMAL_PLACES} decimal places")
        return self


class DecisionInput(ApiModel):
    request: PaymentRequest
    policy: AgentPolicy
    balance: Money
    month_spent: Decimal
    waived_effects: frozenset[RuleEffect] = frozenset()
