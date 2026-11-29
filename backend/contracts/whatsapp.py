from datetime import datetime

from pydantic import Field

from contracts._base import ApiModel, StrictModel


class WhatsAppRegistration(ApiModel):
    phone: str = Field(min_length=8, max_length=20)


class WhatsAppState(ApiModel):
    phone: str | None
    sandbox_display_number: str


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
