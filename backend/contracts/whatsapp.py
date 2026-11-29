from datetime import datetime
from enum import StrEnum

from pydantic import Field

from contracts._base import ApiModel, StrictModel


class WhatsAppRegistration(ApiModel):
    phone: str = Field(min_length=8, max_length=20)


class WhatsAppLinkStatus(StrEnum):
    DISCONNECTED = "disconnected"
    PENDING = "pending"
    ACTIVE = "active"


class WhatsAppConnectionMode(StrEnum):
    SANDBOX = "sandbox"
    OWN_NUMBER = "own_number"


class WhatsAppActivation(ApiModel):
    code: str
    link: str | None
    expires_at: datetime | None


class WhatsAppState(ApiModel):
    phone: str | None
    status: WhatsAppLinkStatus = WhatsAppLinkStatus.DISCONNECTED
    mode: WhatsAppConnectionMode = WhatsAppConnectionMode.SANDBOX
    activation: WhatsAppActivation | None = None
    activated_at: datetime | None = None
    sandbox_display_number: str
    chat_link: str | None = None
    own_number_available: bool = False


class WhatsAppSetupStart(ApiModel):
    redirect_url: str


class ConfirmWhatsAppNumberRequest(ApiModel):
    setup_link_id: str = Field(min_length=1, max_length=64)
    phone_number_id: str = Field(min_length=1, max_length=64)


class KapsoSetupLink(StrictModel):
    setup_link_id: str
    url: str


class KapsoPhoneNumber(StrictModel):
    phone_number_id: str
    customer_id: str | None
    display_phone_number: str | None


class KapsoSandboxSession(StrictModel):
    session_id: str
    status: str
    activation_code: str | None
    activation_link: str | None
    expires_at: datetime | None
    activated_at: datetime | None


class WhatsAppPhoneRecord(StrictModel):
    owner_id: str
    phone_e164: str
    status: WhatsAppLinkStatus
    kapso_session_id: str | None
    activation_code: str | None
    activation_link: str | None
    activation_expires_at: datetime | None
    activated_at: datetime | None
    mode: WhatsAppConnectionMode
    phone_number_id: str | None


class WhatsAppBusinessSetup(StrictModel):
    kapso_customer_id: str
    setup_link_id: str | None


class WhatsAppDocument(StrictModel):
    message_id: str
    phone_number_id: str
    sender_phone: str
    filename: str
    caption: str
    media_url: str | None
    media_id: str | None
    received_at: datetime | None


class WhatsAppUnsupportedMessage(StrictModel):
    message_id: str
    phone_number_id: str
    sender_phone: str
