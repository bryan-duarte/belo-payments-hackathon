from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Date, DateTime, Index, Numeric, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

MONEY_PRECISION = 20
MONEY_SCALE = 6
LABEL_MAX_CHARS = 40
TEXT_MAX_CHARS = 300


class CalendarItemRow(ProductBase):
    __tablename__ = "calendar_items"
    __table_args__ = (
        UniqueConstraint("owner_id", "fingerprint"),
        Index(
            "ix_calendar_items_due",
            "next_run_at",
            postgresql_where=text("status = 'scheduled'"),
        ),
        Index("ix_calendar_items_owner_kind", "owner_id", "kind"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    kind: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    status: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    title: Mapped[str] = mapped_column(String(TEXT_MAX_CHARS))
    subject_key: Mapped[str | None] = mapped_column(String(TEXT_MAX_CHARS))
    payee: Mapped[str | None] = mapped_column(String(TEXT_MAX_CHARS))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(MONEY_PRECISION, MONEY_SCALE))
    currency: Mapped[str | None] = mapped_column(String(LABEL_MAX_CHARS))
    due_date: Mapped[date | None] = mapped_column(Date)
    planned_date: Mapped[date | None] = mapped_column(Date)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    frequency_days: Mapped[int | None]
    last_run_id: Mapped[UUID | None]
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    source_ref: Mapped[str | None] = mapped_column(String(TEXT_MAX_CHARS))
    fingerprint: Mapped[str] = mapped_column(String(TEXT_MAX_CHARS))
    details: Mapped[dict[str, object]] = mapped_column(JSONB)
    order: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    user_edited: Mapped[bool] = mapped_column(default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
