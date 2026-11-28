from datetime import datetime
from uuid import UUID

from contracts._base import ApiModel


class AuditRecord(ApiModel):
    seq: int
    event_id: UUID
    event_type: str
    owner_id: UUID
    subject_id: UUID | None
    summary: str
    payload: dict[str, object]
    evidence: dict[str, object]
    occurred_at: datetime
    recorded_at: datetime
    prev_hash: str
    hash: str


class ChainVerification(ApiModel):
    is_intact: bool
    records_checked: int
    head_hash: str | None
    first_broken_seq: int | None
    reason: str | None
    pending_events: int
    verified_at: datetime
