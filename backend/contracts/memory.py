from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field

from contracts._base import ApiModel, StrictModel

MEMORY_TEXT_MIN_CHARS = 3
MEMORY_TEXT_MAX_CHARS = 280
COUNTERPARTY_MAX_CHARS = 200

HumanAction = Literal["approved", "rejected"]


class MemoryKind(StrEnum):
    PREFERENCE = "preference"
    FACT = "fact"
    FEEDBACK = "feedback"


class MemorySource(StrEnum):
    RUN = "run"
    APPROVAL = "approval"
    REJECTION = "rejection"
    MANUAL = "manual"
    STATEMENT = "statement"


class MemoryRecord(ApiModel):
    id: UUID
    kind: MemoryKind
    text: str
    counterparty: str | None
    source: MemorySource
    source_id: UUID | None
    active: bool
    created_at: datetime
    updated_at: datetime


class MemoryCreate(ApiModel):
    kind: MemoryKind
    text: str = Field(min_length=MEMORY_TEXT_MIN_CHARS, max_length=MEMORY_TEXT_MAX_CHARS)
    counterparty: str | None = Field(default=None, max_length=COUNTERPARTY_MAX_CHARS)


class MemoryUpdate(ApiModel):
    kind: MemoryKind | None = None
    text: str | None = Field(
        default=None, min_length=MEMORY_TEXT_MIN_CHARS, max_length=MEMORY_TEXT_MAX_CHARS
    )
    counterparty: str | None = Field(default=None, max_length=COUNTERPARTY_MAX_CHARS)
    active: bool | None = None


class DecisionMemoryInput(StrictModel):
    owner_id: UUID
    operation_id: UUID
    counterparty: str
    human_action: HumanAction
    note: str | None
    context: str
    decided_at: datetime


class RunMemoryInput(StrictModel):
    owner_id: UUID
    run_id: UUID
    instruction: str
    outcome: str
    counterparty: str | None


MAX_DRAFTS_PER_SOURCE = 3


class MemoryDraft(ApiModel):
    kind: MemoryKind
    text: str = Field(min_length=MEMORY_TEXT_MIN_CHARS, max_length=MEMORY_TEXT_MAX_CHARS)
    counterparty: str | None = Field(default=None, max_length=COUNTERPARTY_MAX_CHARS)


class MemoryDrafts(ApiModel):
    memories: list[MemoryDraft] = Field(default_factory=list, max_length=MAX_DRAFTS_PER_SOURCE)
