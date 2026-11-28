from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import Field

from contracts._base import ApiModel
from contracts.events import DomainEventType

WEBHOOK_TEST_EVENT_TYPE = "webhook.test"
URL_MAX_LENGTH = 2048
DESCRIPTION_MAX_LENGTH = 200


class WebhookFormat(StrEnum):
    GENERIC = "generic"
    SLACK = "slack"


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class WebhookCreate(ApiModel):
    url: str = Field(min_length=1, max_length=URL_MAX_LENGTH)
    event_types: frozenset[DomainEventType] = Field(min_length=1)
    description: str | None = Field(default=None, max_length=DESCRIPTION_MAX_LENGTH)


class WebhookUpdate(ApiModel):
    url: str | None = Field(default=None, min_length=1, max_length=URL_MAX_LENGTH)
    event_types: frozenset[DomainEventType] | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, max_length=DESCRIPTION_MAX_LENGTH)
    active: bool | None = None


class Webhook(ApiModel):
    id: UUID
    url: str
    format: WebhookFormat
    event_types: frozenset[DomainEventType]
    description: str | None
    active: bool
    secret_hint: str
    created_at: datetime


class WebhookWithSecret(Webhook):
    """Returned only on create and on rotate: the one time the full signing secret is shown."""

    secret: str


class WebhookDelivery(ApiModel):
    id: UUID
    webhook_id: UUID
    event_id: UUID
    event_type: str
    summary: str
    status: DeliveryStatus
    attempts: int
    response_status: int | None
    last_error: str | None
    next_attempt_at: datetime | None
    created_at: datetime
    delivered_at: datetime | None


class WebhookEventTypeInfo(ApiModel):
    type: DomainEventType
    label: str
