from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

E164_MAX_LENGTH = 16
STATUS_MAX_LENGTH = 16
SESSION_ID_MAX_LENGTH = 64
ACTIVATION_CODE_MAX_LENGTH = 32
ACTIVATION_LINK_MAX_LENGTH = 512


class WhatsAppPhoneRow(ProductBase):
    __tablename__ = "whatsapp_phones"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    phone_e164: Mapped[str] = mapped_column(String(E164_MAX_LENGTH), unique=True)
    status: Mapped[str] = mapped_column(String(STATUS_MAX_LENGTH), server_default="active")
    kapso_session_id: Mapped[str | None] = mapped_column(String(SESSION_ID_MAX_LENGTH))
    activation_code: Mapped[str | None] = mapped_column(String(ACTIVATION_CODE_MAX_LENGTH))
    activation_link: Mapped[str | None] = mapped_column(String(ACTIVATION_LINK_MAX_LENGTH))
    activation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    mode: Mapped[str] = mapped_column(String(STATUS_MAX_LENGTH), server_default="sandbox")
    phone_number_id: Mapped[str | None] = mapped_column(String(SESSION_ID_MAX_LENGTH), unique=True)
    webhook_id: Mapped[str | None] = mapped_column(String(SESSION_ID_MAX_LENGTH))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WhatsAppBusinessSetupRow(ProductBase):
    """The Kapso customer of an owner and the setup link of their last Meta signup."""

    __tablename__ = "whatsapp_business_setups"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    kapso_customer_id: Mapped[str] = mapped_column(String(SESSION_ID_MAX_LENGTH))
    setup_link_id: Mapped[str | None] = mapped_column(String(SESSION_ID_MAX_LENGTH))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
