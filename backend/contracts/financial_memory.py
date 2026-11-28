from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from pydantic import Field

from contracts._base import ApiModel, StrictModel
from contracts.money import Money
from contracts.statements import BankRef, LlmExtraction

SPEND_CATEGORIES = (
    "groceries",
    "fast_food",
    "restaurants",
    "coffee",
    "delivery",
    "health",
    "pharmacy",
    "fitness",
    "transport",
    "fuel",
    "streaming",
    "telecom",
    "utilities",
    "housing",
    "education",
    "shopping",
    "electronics",
    "travel",
    "entertainment",
    "insurance",
    "financial",
    "pets",
    "other",
)
OTHER_CATEGORY = "other"
LIFE_DOMAINS = (
    "medical",
    "childcare",
    "insurance",
    "wellness",
    "moving",
    "housing",
    "utility_setup",
    "lending",
    "investment",
    "gifting",
    "wedding",
    "travel",
    "discretionary",
)


class CommitmentKind(StrEnum):
    BILL = "bill"
    SUBSCRIPTION = "subscription"
    HABIT = "habit"
    CREDIT = "credit"


class Cadence(StrEnum):
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"


class FactStatus(StrEnum):
    PROVISIONAL = "provisional"
    ACTIVE = "active"
    WEAKENING = "weakening"
    RETIRED = "retired"


class GenerationMode(StrEnum):
    BACKFILL = "backfill"
    DAILY = "daily"


class Certainty(StrEnum):
    CONFIRMED = "confirmed"
    POSSIBLE = "possible"


class MerchantEvidence(StrictModel):
    """What the classifier sees about one merchant key. No owner data."""

    merchant_key: str
    brand_display: str
    descriptors: list[str]
    occurrences: int
    amount_median: float
    currency: str
    directions: list[str]


class MerchantProfile(StrictModel):
    """What a merchant is. Every default is the answer that stays silent when wrong."""

    merchant_key: str
    commitment_kind: CommitmentKind = CommitmentKind.HABIT
    spend_category: str = OTHER_CATEGORY
    is_merchant_spend: bool = True
    is_person: bool = False
    is_own_transfer: bool = False
    is_online: bool = False
    discount_worthy: float = 0.0
    life_domains: tuple[str, ...] = ()
    brand_display: str = ""

    @classmethod
    def silent_default(cls, merchant_key: str, brand_display: str = "") -> "MerchantProfile":
        return cls(merchant_key=merchant_key, brand_display=brand_display)

    def in_domain(self, domain: str) -> bool:
        return domain in self.life_domains


class FactDraft(StrictModel):
    """One semantic fact to store. The repository owns `id` and `version`."""

    fact_key: str
    dimension: str
    subject_key: str
    subject_display: str
    statement: str
    structured: dict[str, object]
    support: dict[str, object]
    confidence: float
    status: FactStatus


class FinancialFact(ApiModel):
    id: UUID
    fact_key: str
    dimension: str
    subject_key: str
    subject_display: str
    statement: str
    structured: dict[str, object]
    support: dict[str, object]
    confidence: float
    status: FactStatus
    version: int
    updated_at: datetime


class EventDraft(StrictModel):
    dedup_key: str
    event_type: str
    life_domain: str | None
    title: str
    narrative: str
    importance: float
    certainty: Certainty
    occurred_at: date
    evidence: dict[str, object]
    structured: dict[str, object]


class FinancialEvent(ApiModel):
    id: UUID
    dedup_key: str
    event_type: str
    life_domain: str | None
    title: str
    narrative: str
    importance: float
    certainty: Certainty
    occurred_at: date
    evidence: dict[str, object]
    structured: dict[str, object]


class SubscriptionView(ApiModel):
    subject_key: str
    display: str
    amount: Money
    cadence: Cadence
    expected_next: date
    bank_slug: str | None
    card_last4: str | None
    discount_worthy: float


class MerchantSpend(ApiModel):
    subject_key: str
    display: str
    spend_category: str
    monthly_amount: Money
    visits_per_month: float
    median_gap_days: float | None
    discount_worthy: float


class FinancialProfile(ApiModel):
    banks: list[BankRef]
    cards: list[str]
    subscriptions: list[SubscriptionView]
    top_merchants: list[MerchantSpend]
    category_shares: dict[str, float]
    salary_day: int | None
    facts: list[FinancialFact]
    recent_events: list[FinancialEvent]


class GenerationReport(ApiModel):
    mode: GenerationMode
    transactions: int
    merchants_classified: int
    facts_new: int
    facts_updated: int
    facts_retired: int
    events_new: int


class FactStatementDraft(LlmExtraction):
    signal_id: str
    statement: str


class FactStatementDrafts(LlmExtraction):
    statements: list[FactStatementDraft] = Field(default_factory=list)


class EventTitleDraft(LlmExtraction):
    signal_id: str
    title: str
    narrative: str = ""


class EventTitleDrafts(LlmExtraction):
    events: list[EventTitleDraft] = Field(default_factory=list)
