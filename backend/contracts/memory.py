from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, Field, StringConstraints

from contracts._base import ApiModel, StrictModel

MEMORY_TEXT_MIN_CHARS = 3
MEMORY_TEXT_MAX_CHARS = 280
COUNTERPARTY_MAX_CHARS = 200

NUL_CHARACTER = "\x00"

HumanAction = Literal["approved", "rejected"]


def _reject_nul_character(text: str) -> str:
    if NUL_CHARACTER in text:
        raise ValueError("must not contain a NUL character")
    return text


MemoryText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=MEMORY_TEXT_MIN_CHARS, max_length=MEMORY_TEXT_MAX_CHARS
    ),
    AfterValidator(_reject_nul_character),
]
Counterparty = Annotated[
    str,
    StringConstraints(max_length=COUNTERPARTY_MAX_CHARS),
    AfterValidator(_reject_nul_character),
]


class MemoryKind(StrEnum):
    PREFERENCE = "preference"
    FACT = "fact"
    FEEDBACK = "feedback"
    EVENT = "event"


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
    text: MemoryText
    counterparty: Counterparty | None = None


class MemoryUpdate(ApiModel):
    kind: MemoryKind | None = None
    text: MemoryText | None = None
    counterparty: Counterparty | None = None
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
    text: MemoryText
    counterparty: Counterparty | None = None


class MemoryDrafts(ApiModel):
    memories: list[MemoryDraft] = Field(default_factory=list, max_length=MAX_DRAFTS_PER_SOURCE)
