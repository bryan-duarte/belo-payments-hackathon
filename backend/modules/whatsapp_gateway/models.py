from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

E164_MAX_LENGTH = 16


class WhatsAppPhoneRow(ProductBase):
    __tablename__ = "whatsapp_phones"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    phone_e164: Mapped[str] = mapped_column(String(E164_MAX_LENGTH), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
