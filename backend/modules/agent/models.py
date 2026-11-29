from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

PURPOSE_MAX_CHARS = 20


class AgentRunRow(ProductBase):
    __tablename__ = "agent_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    instruction: Mapped[str]
    status: Mapped[str] = mapped_column(index=True)
    summary: Mapped[str | None]
    limit_hit: Mapped[str | None]
    operation_id: Mapped[UUID | None]
    purpose: Mapped[str] = mapped_column(String(PURPOSE_MAX_CHARS), server_default="chat")
    calendar_item_id: Mapped[UUID | None] = mapped_column(index=True)
    title: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class AgentRunEventRow(ProductBase):
    __tablename__ = "agent_run_events"

    seq: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    type: Mapped[str]
    payload: Mapped[dict[str, object]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
