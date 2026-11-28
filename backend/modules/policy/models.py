from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase


class AgentPolicyRow(ProductBase):
    __tablename__ = "agent_policies"
    __table_args__ = (
        UniqueConstraint("owner_id", "version"),
        Index(
            "uq_agent_policies_one_active_per_owner",
            "owner_id",
            unique=True,
            postgresql_where=text("active"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    version: Mapped[int]
    active: Mapped[bool]
    allowed_operations: Mapped[list[str]] = mapped_column(JSONB)
    limits: Mapped[dict[str, dict[str, str]]] = mapped_column(JSONB)
    blocked_counterparties: Mapped[list[str]] = mapped_column(JSONB)
    counterparty_limits: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    risk: Mapped[dict[str, str]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
