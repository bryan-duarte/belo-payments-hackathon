from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase


class GmailConnectionRow(ProductBase):
    __tablename__ = "gmail_connections"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    connected_account_id: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str]
    trigger_id: Mapped[str | None]
    email_address: Mapped[str | None]
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
