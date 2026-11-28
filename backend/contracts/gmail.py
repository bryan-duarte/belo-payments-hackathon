from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import Field

from contracts._base import ApiModel, StrictModel

CONNECTED_ACCOUNT_ID_MAX_LENGTH = 128


class GmailConnectionStatus(StrEnum):
    INITIATED = "initiated"
    ACTIVE = "active"
    FAILED = "failed"
    EXPIRED = "expired"
    DISCONNECTED = "disconnected"


class GmailConnectionState(ApiModel):
    status: GmailConnectionStatus
    email_address: str | None
    connected_at: datetime | None


class GmailConnectStart(ApiModel):
    redirect_url: str


class GmailConfirmRequest(ApiModel):
    connected_account_id: str = Field(min_length=1, max_length=CONNECTED_ACCOUNT_ID_MAX_LENGTH)


class MailAttachment(StrictModel):
    attachment_id: str
    filename: str
    mime_type: str | None


class MailMessage(StrictModel):
    message_id: str
    thread_id: str | None
    sender: str
    subject: str
    body_text: str
    received_at: datetime
    attachments: tuple[MailAttachment, ...]


class MailTriggerEvent(StrictModel):
    owner_id: UUID
    connected_account_id: str
    message: MailMessage


class McpEndpoint(StrictModel):
    url: str
    headers: dict[str, str]
