from datetime import datetime
from enum import StrEnum
from uuid import UUID

from contracts._base import ApiModel
from contracts.money import Money


class InboxItemKind(StrEnum):
    RUN = "run"
    APPROVAL = "approval"
    SUGGESTION = "suggestion"
    NOTICE = "notice"


class InboxItem(ApiModel):
    kind: InboxItemKind
    id: UUID
    run_id: UUID | None
    title: str
    subtitle: str | None
    status: str
    needs_you: bool
    amount: Money | None = None
    link: str | None = None
    offers_found: int | None = None
    at: datetime


class InboxCounts(ApiModel):
    total: int
    needs_you: int
    running: int
    suggestions: int


class InboxView(ApiModel):
    items: list[InboxItem]
    counts: InboxCounts
