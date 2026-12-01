from datetime import datetime
from enum import StrEnum
from uuid import UUID

from contracts._base import ApiModel
from contracts.agent import RunPurpose
from contracts.money import Money


class InboxItemKind(StrEnum):
    RUN = "run"
    APPROVAL = "approval"
    SUGGESTION = "suggestion"
    NOTICE = "notice"


class PaymentStatus(StrEnum):
    """Where a payment of a thread stands: Belo bill payments lead the Bandeja."""

    TO_PAY = "to_pay"
    PAID = "paid"
    BLOCKED = "blocked"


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
    payment: PaymentStatus | None = None
    purpose: RunPurpose | None = None
    scheduled: bool = False
    """True for a run of a calendar item, False for a run that the user asked for."""
    at: datetime


class InboxCounts(ApiModel):
    total: int
    needs_you: int
    running: int
    suggestions: int


class InboxView(ApiModel):
    items: list[InboxItem]
    counts: InboxCounts
