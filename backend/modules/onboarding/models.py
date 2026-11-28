from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Identity, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

LABEL_MAX_CHARS = 40


class OnboardingSessionRow(ProductBase):
    __tablename__ = "onboarding_sessions"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    step: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    status: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    banks: Mapped[list[dict[str, object]]] = mapped_column(JSONB, server_default="[]")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class OnboardingMessageRow(ProductBase):
    __tablename__ = "onboarding_messages"
    __table_args__ = (
        Index("ix_onboarding_messages_owner_seq", "owner_id", "seq"),
        Index(
            "ix_onboarding_messages_open_forms",
            "owner_id",
            postgresql_where=text("form_id IS NOT NULL AND NOT answered"),
        ),
    )

    seq: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    owner_id: Mapped[UUID]
    role: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    kind: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    payload: Mapped[dict[str, object]] = mapped_column(JSONB)
    form_id: Mapped[UUID | None] = mapped_column(unique=True)
    answered: Mapped[bool] = mapped_column(default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
