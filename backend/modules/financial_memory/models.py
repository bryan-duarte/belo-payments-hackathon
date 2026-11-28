from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import Date, DateTime, Float, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import AgentBase

KEY_MAX_CHARS = 200
LABEL_MAX_CHARS = 40
STATEMENT_MAX_CHARS = 400


class MerchantProfileRow(AgentBase):
    """Classification cache, one row per owner and merchant key.

    The key comes from statement text that the user controls, so a shared row lets one
    user change the classification for every other user.
    """

    __tablename__ = "merchant_profiles"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    merchant_key: Mapped[str] = mapped_column(String(KEY_MAX_CHARS), primary_key=True)
    commitment_kind: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    spend_category: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    is_merchant_spend: Mapped[bool]
    is_own_transfer: Mapped[bool]
    is_online: Mapped[bool]
    discount_worthy: Mapped[float] = mapped_column(Float)
    life_domains: Mapped[list[str]] = mapped_column(JSONB)
    brand_display: Mapped[str] = mapped_column(String(KEY_MAX_CHARS))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FinancialFactRow(AgentBase):
    __tablename__ = "financial_facts"
    __table_args__ = (UniqueConstraint("owner_id", "fact_key"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    fact_key: Mapped[str] = mapped_column(String(KEY_MAX_CHARS))
    dimension: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    subject_key: Mapped[str] = mapped_column(String(KEY_MAX_CHARS))
    subject_display: Mapped[str] = mapped_column(String(KEY_MAX_CHARS))
    statement: Mapped[str] = mapped_column(String(STATEMENT_MAX_CHARS))
    structured: Mapped[dict[str, object]] = mapped_column(JSONB)
    support: Mapped[dict[str, object]] = mapped_column(JSONB)
    confidence: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class FinancialEventRow(AgentBase):
    __tablename__ = "financial_events"
    __table_args__ = (
        UniqueConstraint("owner_id", "dedup_key"),
        Index("ix_financial_events_owner_occurred", "owner_id", "occurred_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    dedup_key: Mapped[str] = mapped_column(String(KEY_MAX_CHARS))
    event_type: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    life_domain: Mapped[str | None] = mapped_column(String(LABEL_MAX_CHARS))
    title: Mapped[str] = mapped_column(String(KEY_MAX_CHARS))
    narrative: Mapped[str] = mapped_column(String(STATEMENT_MAX_CHARS))
    importance: Mapped[float] = mapped_column(Float)
    certainty: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    occurred_at: Mapped[date] = mapped_column(Date)
    evidence: Mapped[dict[str, object]] = mapped_column(JSONB)
    structured: Mapped[dict[str, object]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
