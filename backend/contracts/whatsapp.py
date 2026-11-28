from pydantic import Field

from contracts._base import ApiModel


class WhatsAppRegistration(ApiModel):
    phone: str = Field(min_length=8, max_length=20)


class WhatsAppState(ApiModel):
    phone: str | None
    sandbox_display_number: str
