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


class DomainEvent(StrictModel):
    event_id: UUID = Field(default_factory=uuid4)
    type: DomainEventType
    owner_id: UUID
    subject_id: UUID | None
    summary: str
    payload: dict[str, object] = Field(default_factory=dict)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
