from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

LABEL_MAX_CHARS = 40
TEXT_MAX_CHARS = 300


class InboundMessageRow(ProductBase):
    __tablename__ = "inbound_messages"
    __table_args__ = (UniqueConstraint("source", "external_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    source: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    external_id: Mapped[str] = mapped_column(String(TEXT_MAX_CHARS))
    sender: Mapped[str] = mapped_column(String(TEXT_MAX_CHARS))
    subject: Mapped[str] = mapped_column(String(TEXT_MAX_CHARS))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str | None] = mapped_column(String(LABEL_MAX_CHARS))
    kind_confidence: Mapped[float | None]
    status: Mapped[str] = mapped_column(String(LABEL_MAX_CHARS))
    result_ref: Mapped[str | None] = mapped_column(String(TEXT_MAX_CHARS))
    error: Mapped[str | None] = mapped_column(String(TEXT_MAX_CHARS))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
