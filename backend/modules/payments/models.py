from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Numeric, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

MONEY_PRECISION = 20
MONEY_SCALE = 6


class OperationRow(ProductBase):
    __tablename__ = "operations"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    run_id: Mapped[UUID | None] = mapped_column(index=True)
    kind: Mapped[str]
    account_id: Mapped[str]
    counterparty: Mapped[str]
    amount: Mapped[Decimal] = mapped_column(Numeric(MONEY_PRECISION, MONEY_SCALE))
    currency: Mapped[str]
    reason: Mapped[str]
    agent_confidence: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    status: Mapped[str] = mapped_column(index=True)
    transfer_id: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class OperationDecisionRow(ProductBase):
    __tablename__ = "operation_decisions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    operation_id: Mapped[UUID] = mapped_column(ForeignKey("operations.id"), index=True)
    actor: Mapped[str]
    verdict: Mapped[str]
    rule_results: Mapped[list[dict[str, str]]] = mapped_column(JSONB)
    explanation: Mapped[str]
    policy_id: Mapped[UUID | None]
    policy_version: Mapped[int | None]
    note: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
