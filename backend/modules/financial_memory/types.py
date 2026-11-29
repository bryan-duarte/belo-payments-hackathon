from dataclasses import dataclass
from datetime import date
from typing import Literal

Direction = Literal["debit", "credit"]


@dataclass(frozen=True)
class Txn:
    """One normalized statement row. `amount` is positive. `direction` carries the sign."""

    id: str
    posted_at: date
    amount: float
    direction: Direction
    currency: str
    merchant_key: str
    brand_display: str
    description: str
    bank_slug: str
    card_last4: str | None
    category: str = ""
    is_own_transfer: bool = False

    @property
    def is_debit(self) -> bool:
        return self.direction == "debit"


@dataclass(frozen=True)
class Signal:
    """A measured pattern. Code computes every value. A model only names it."""

    signal_id: str
    type: str
    subject_key: str
    subject_display: str
    dimension: str | None
    measurement: dict[str, object]
    evidence: tuple[Txn, ...] = ()
    confidence: float = 0.5

    @property
    def transaction_ids(self) -> list[str]:
        return [txn.id for txn in self.evidence]


DIM_MERCHANT_AFFINITY = "merchant_affinity"
DIM_CATEGORY_PREFERENCE = "category_preference"
DIM_TEMPORAL_RHYTHM = "temporal_rhythm"
DIM_CYCLE_ANCHOR = "cycle_anchor"
DIM_COMMITMENT = "commitment"
DIM_SPENDING_STYLE = "spending_style"
DIM_CHANNEL_PREFERENCE = "channel_preference"
DIM_SOCIAL_FINANCIAL = "social_financial"
DIM_INCOME_PROFILE = "income_profile"
DIM_SERVICE_USAGE = "service_usage"
DIM_CARD_BEHAVIOR = "card_behavior"

SIG_RECURRENCE = "recurrence"
SIG_COMMITMENT_DRIFT = "commitment_drift"
SIG_INCOME_EVENT = "income_event"
SIG_ACQUISITION = "acquisition"
SIG_AMOUNT_PROFILE = "amount_profile"
SIG_SPEND_ANOMALY = "spend_anomaly"
SIG_DAY_OF_MONTH_ANCHOR = "day_of_month_anchor"

SIG_TRAIT_MERCHANT_AFFINITY = "trait_merchant_affinity"
SIG_TRAIT_CATEGORY_PREFERENCE = "trait_category_preference"
SIG_TRAIT_BRAND_SWITCH = "trait_brand_switch"
SIG_TRAIT_DAY_OF_WEEK = "trait_day_of_week"
SIG_TRAIT_TICKET_SIZE = "trait_ticket_size"
SIG_TRAIT_VOLATILITY = "trait_volatility"
SIG_TRAIT_ROUND_AMOUNT = "trait_round_amount"
SIG_TRAIT_CHANNEL = "trait_channel"
SIG_TRAIT_SOCIAL_TRANSFER = "trait_social_transfer"
SIG_TRAIT_SERVICE_USAGE = "trait_service_usage"
SIG_TRAIT_CARD_CHARGE = "trait_card_charge"
TRAIT_SIGNAL_TYPES = frozenset(
    {
        SIG_TRAIT_MERCHANT_AFFINITY,
        SIG_TRAIT_CATEGORY_PREFERENCE,
        SIG_TRAIT_BRAND_SWITCH,
        SIG_TRAIT_DAY_OF_WEEK,
        SIG_TRAIT_TICKET_SIZE,
        SIG_TRAIT_VOLATILITY,
        SIG_TRAIT_ROUND_AMOUNT,
        SIG_TRAIT_CHANNEL,
        SIG_TRAIT_SOCIAL_TRANSFER,
        SIG_TRAIT_SERVICE_USAGE,
        SIG_TRAIT_CARD_CHARGE,
    }
)
MEASURED_TRAIT_TYPES = frozenset(
    {SIG_TRAIT_MERCHANT_AFFINITY, SIG_TRAIT_SERVICE_USAGE, SIG_TRAIT_CARD_CHARGE}
)
"""Traits whose memory is the measurement itself: every count and total belongs in the text."""
SINGLE_OBSERVATION_TRAIT_TYPES = frozenset({SIG_TRAIT_SERVICE_USAGE, SIG_TRAIT_CARD_CHARGE})

SIG_LIFE_NEW_COMMITMENT = "life_new_commitment"
SIG_LIFE_HOUSING_COST_CHANGE = "life_housing_cost_change"
SIG_LIFE_RELOCATION = "life_relocation"
SIG_LIFE_WELLNESS_START = "life_wellness_start"
SIG_LIFE_MEDICAL_CLUSTER = "life_medical_cluster"
SIG_LIFE_WINDFALL = "life_windfall"
SIG_LIFE_INCOME_CHANGE = "life_income_change"
SIG_LIFE_FINANCIAL_STRESS = "life_financial_stress"
SIG_LIFE_NEW_DEBT = "life_new_debt"
SIG_LIFE_INVESTMENT_START = "life_investment_start"
SIG_LIFE_GIFT_SPIKE = "life_gift_spike"
SIG_LIFE_WEDDING_PLANNING = "life_wedding_planning"
SIG_LIFE_TRAVEL_CLUSTER = "life_travel_cluster"

CADENCE_LABELS = {
    "weekly": "semanal",
    "biweekly": "quincenal",
    "monthly": "mensual",
    "quarterly": "trimestral",
    "annual": "anual",
}
SPANISH_WEEKDAYS = {
    "Monday": "lunes",
    "Tuesday": "martes",
    "Wednesday": "miércoles",
    "Thursday": "jueves",
    "Friday": "viernes",
    "Saturday": "sábados",
    "Sunday": "domingos",
}


def cadence_label(cadence: object) -> str:
    return CADENCE_LABELS.get(str(cadence), str(cadence))


def weekday_label(weekday: object) -> str:
    return SPANISH_WEEKDAYS.get(str(weekday), str(weekday))
