from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import Field

from contracts._base import StrictModel


class DomainEventType(StrEnum):
    RUN_STARTED = "run.started"
    RUN_COMPLETED = "run.completed"
    RUN_FAILED = "run.failed"
    RUN_STOPPED = "run.stopped"
    OPERATION_PENDING_APPROVAL = "operation.pending_approval"
    OPERATION_EXECUTED = "operation.executed"
    OPERATION_BLOCKED = "operation.blocked"
    OPERATION_REJECTED = "operation.rejected"
    SUGGESTION_CREATED = "suggestion.created"
    POLICY_UPDATED = "policy.updated"
    GMAIL_CONNECTED = "gmail.connected"
    MESSAGE_FLAGGED = "message.flagged"
    STATEMENT_INGESTED = "statement.ingested"
    MEMORY_GENERATED = "memory.generated"
    CALENDAR_ITEM_CREATED = "calendar.item_created"
    CALENDAR_ITEM_DUE = "calendar.item_due"
    BILL_DETECTED = "bill.detected"
    BELO_ORDER_PREPARED = "belo_order.prepared"
    BELO_ORDER_PAID = "belo_order.paid"
    ONBOARDING_COMPLETED = "onboarding.completed"


class DomainEvent(StrictModel):
    event_id: UUID = Field(default_factory=uuid4)
    type: DomainEventType
    owner_id: UUID
    subject_id: UUID | None
    summary: str
    payload: dict[str, object] = Field(default_factory=dict)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
