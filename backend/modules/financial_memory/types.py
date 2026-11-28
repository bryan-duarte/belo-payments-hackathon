from dataclasses import dataclass, field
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
    extra: dict[str, object] = field(default_factory=dict)

    @property
    def transaction_ids(self) -> list[str]:
        return [txn.id for txn in self.evidence]
