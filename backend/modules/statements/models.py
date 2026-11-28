from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

MONEY_PRECISION = 20
MONEY_SCALE = 6


def money_column(nullable: bool = False) -> Mapped[Decimal]:
    return mapped_column(Numeric(MONEY_PRECISION, MONEY_SCALE), nullable=nullable)


class BankProfileRow(ProductBase):
    __tablename__ = "bank_profiles"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(primary_key=True)
    display_name: Mapped[str]
    password_enc: Mapped[str | None]
    password_hint: Mapped[str | None]
    password_format: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class StatementRow(ProductBase):
    __tablename__ = "statements"
    __table_args__ = (
        UniqueConstraint("owner_id", "sha256", name="uq_statements_owner_sha256"),
        UniqueConstraint(
            "owner_id", "source", "source_ref", "filename", name="uq_statements_owner_source_file"
        ),
        Index("ix_statements_owner_bank_status", "owner_id", "bank_slug", "status"),
        Index("ix_statements_status", "status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    bank_slug: Mapped[str]
    source: Mapped[str]
    source_ref: Mapped[str]
    filename: Mapped[str]
    attachment_id: Mapped[str | None]
    status: Mapped[str]
    error: Mapped[str | None]
    sha256: Mapped[str | None]
    pdf_enc: Mapped[str | None] = mapped_column(Text)
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str | None]
    total_due: Mapped[Decimal | None] = money_column(nullable=True)
    minimum_due: Mapped[Decimal | None] = money_column(nullable=True)
    card_last4: Mapped[str | None]
    transaction_count: Mapped[int] = mapped_column(default=0, server_default="0")
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class StatementTransactionRow(ProductBase):
    __tablename__ = "statement_transactions"
    __table_args__ = (
        UniqueConstraint(
            "owner_id", "fingerprint", name="uq_statement_transactions_owner_fingerprint"
        ),
        Index("ix_statement_transactions_owner_posted", "owner_id", "posted_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    statement_id: Mapped[UUID] = mapped_column(
        ForeignKey("statements.id", ondelete="CASCADE"), index=True
    )
    bank_slug: Mapped[str]
    card_last4: Mapped[str | None]
    posted_at: Mapped[date] = mapped_column(Date)
    description: Mapped[str]
    amount: Mapped[Decimal] = money_column()
    currency: Mapped[str]
    direction: Mapped[str]
    installment: Mapped[str | None]
    fingerprint: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
