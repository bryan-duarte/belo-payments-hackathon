from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, false, func
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase


class UserRow(ProductBase):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    password_hash: Mapped[str]
    nickname: Mapped[str | None] = mapped_column(unique=True)
    is_demo: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
