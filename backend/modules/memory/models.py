from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from contracts.memory import COUNTERPARTY_MAX_CHARS, MEMORY_TEXT_MAX_CHARS
from core.db.base import AgentBase

KIND_MAX_CHARS = 20
SOURCE_MAX_CHARS = 20


class MemoryRow(AgentBase):
    __tablename__ = "memories"
    __table_args__ = (Index("ix_memories_owner_id_active", "owner_id", "active"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID]
    kind: Mapped[str] = mapped_column(String(KIND_MAX_CHARS))
    text: Mapped[str] = mapped_column(String(MEMORY_TEXT_MAX_CHARS))
    counterparty: Mapped[str | None] = mapped_column(String(COUNTERPARTY_MAX_CHARS))
    source: Mapped[str] = mapped_column(String(SOURCE_MAX_CHARS))
    source_id: Mapped[UUID | None]
    active: Mapped[bool] = mapped_column(default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
