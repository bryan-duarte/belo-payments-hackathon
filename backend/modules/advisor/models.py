from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase


class SuggestionRow(ProductBase):
    __tablename__ = "suggestions"
    __table_args__ = (
        UniqueConstraint("owner_id", "fingerprint"),
        Index("ix_suggestions_owner_status_created", "owner_id", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    kind: Mapped[str]
    severity: Mapped[str]
    status: Mapped[str]
    fingerprint: Mapped[str]
    title: Mapped[str]
    insight: Mapped[str]
    action: Mapped[dict[str, object]] = mapped_column(JSONB)
    evidence: Mapped[list[str]] = mapped_column(JSONB)
    trigger: Mapped[str]
    run_id: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
