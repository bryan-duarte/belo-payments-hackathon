from datetime import datetime
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from contracts._base import ApiModel


class SuggestionKind(StrEnum):
    DUPLICATE_CHARGE = "duplicate_charge"
    UNKNOWN_MERCHANT = "unknown_merchant"
    UPCOMING_BILL = "upcoming_bill"
    SUBSCRIPTIONS_REVIEW = "subscriptions_review"
    PRICE_INCREASE = "price_increase"
    FOREIGN_CURRENCY_CHARGE = "foreign_currency_charge"


class SuggestionSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    HIGH = "high"


class SuggestionStatus(StrEnum):
    OPEN = "open"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"


class SuggestionActionKind(StrEnum):
    FREEZE_CARD = "freeze_card"
    AGENT_RUN = "agent_run"
    ACKNOWLEDGE = "acknowledge"


class ScanTrigger(StrEnum):
    SCHEDULED = "scheduled"
    MANUAL = "manual"


class SuggestionAction(ApiModel):
    """What accepting the suggestion does. The advisor never runs it on its own."""

    kind: SuggestionActionKind
    label: str
    card_id: str | None = None
    instruction: str | None = None

    @model_validator(mode="after")
    def _has_what_the_kind_needs(self) -> Self:
        if self.kind is SuggestionActionKind.FREEZE_CARD and self.card_id is None:
            raise ValueError("freeze_card needs card_id")
        if self.kind is SuggestionActionKind.AGENT_RUN and not self.instruction:
            raise ValueError("agent_run needs instruction")
        return self


class SuggestionDraft(ApiModel):
    """A detector's finding before it is stored. The fingerprint makes rescans idempotent."""

    kind: SuggestionKind
    severity: SuggestionSeverity
    fingerprint: str
    title: str
    insight: str
    action: SuggestionAction
    evidence: list[str] = Field(default_factory=list)


class Suggestion(ApiModel):
    id: UUID
    kind: SuggestionKind
    severity: SuggestionSeverity
    status: SuggestionStatus
    title: str
    insight: str
    action: SuggestionAction
    evidence: list[str]
    trigger: ScanTrigger
    run_id: UUID | None
    created_at: datetime
    resolved_at: datetime | None


class ScanResult(ApiModel):
    trigger: ScanTrigger
    scanned_transactions: int
    created: list[Suggestion]
    already_known: int
