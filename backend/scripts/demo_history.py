"""Sixty days of believable account history for every seeded demo owner.

The plan is deterministic so the proactive advisor and the risk score always find the same
things to talk about: monthly salary and rent, weekly groceries, recurring subscriptions, a
Netflix charge billed twice in one day, and one unknown USD merchant two days ago.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from contracts.belo import TransactionDirection
from contracts.money import Currency

HISTORY_DAYS = 60
SEED_HOUR_UTC = 15
DUPLICATE_CHARGE_GAP = timedelta(minutes=3)

DEBIT = TransactionDirection.DEBIT
CREDIT = TransactionDirection.CREDIT


@dataclass(frozen=True)
class PlannedTransaction:
    days_ago: int
    currency: Currency
    counterparty: str
    direction: TransactionDirection
    amount: Decimal
    category: str
    offset: timedelta = timedelta()

    def signed_amount(self) -> Decimal:
        return self.amount if self.direction is CREDIT else -self.amount

    def executed_at(self, now: datetime) -> datetime:
        day = (now - timedelta(days=self.days_ago)).replace(
            hour=SEED_HOUR_UTC, minute=0, second=0, microsecond=0
        )
        return day + self.offset


def _monthly(
    days: tuple[int, ...],
    currency: Currency,
    counterparty: str,
    direction: TransactionDirection,
    amount: str,
    category: str,
) -> list[PlannedTransaction]:
    return [
        PlannedTransaction(day, currency, counterparty, direction, Decimal(amount), category)
        for day in days
    ]


GROCERY_AMOUNTS_ARS = ("48250", "39900", "61120", "44780", "52300", "38450", "57990", "46210")
UBER_AMOUNTS_ARS = ("6850", "8420", "7190", "9030", "6400", "7760")

DEMO_HISTORY: tuple[PlannedTransaction, ...] = (
    *_monthly((58, 28), Currency.ARS, "Estudio Contable Sur SRL", CREDIT, "950000", "income"),
    *_monthly((57, 27), Currency.ARS, "Inmobiliaria Palermo", DEBIT, "650000", "rent"),
    *_monthly((50, 20), Currency.ARS, "Megatlon", DEBIT, "32000", "subscriptions"),
    *_monthly((55, 25), Currency.ARS, "Edesur", DEBIT, "21500", "utilities"),
    *_monthly((48, 18), Currency.ARS, "Personal Flow", DEBIT, "18900", "utilities"),
    *(
        PlannedTransaction(day, Currency.ARS, "Carrefour", DEBIT, Decimal(amount), "groceries")
        for day, amount in zip((56, 49, 42, 35, 28, 21, 14, 7), GROCERY_AMOUNTS_ARS, strict=True)
    ),
    *(
        PlannedTransaction(day, Currency.ARS, "Uber", DEBIT, Decimal(amount), "transport")
        for day, amount in zip((53, 44, 33, 22, 12, 5), UBER_AMOUNTS_ARS, strict=True)
    ),
    PlannedTransaction(40, Currency.USD, "Acme Corp", CREDIT, Decimal("420"), "income"),
    *_monthly((52, 22), Currency.USD, "Netflix", DEBIT, "15.99", "subscriptions"),
    PlannedTransaction(
        22,
        Currency.USD,
        "Netflix",
        DEBIT,
        Decimal("15.99"),
        "subscriptions",
        offset=DUPLICATE_CHARGE_GAP,
    ),
    *_monthly((50, 20), Currency.USD, "Spotify", DEBIT, "11.99", "subscriptions"),
    *_monthly((47, 17), Currency.USD, "Apple iCloud", DEBIT, "2.99", "subscriptions"),
    *_monthly((45, 15), Currency.USD, "Amazon Web Services", DEBIT, "23.40", "cloud"),
    PlannedTransaction(2, Currency.USD, "QPX*DIGITAL SVCS 7781", DEBIT, Decimal("189"), "unknown"),
    *_monthly(
        (56, 49, 42, 35, 28, 21, 14, 7), Currency.USDC, "Belo Rendimientos", CREDIT, "0.41", "yield"
    ),
)


@dataclass(frozen=True)
class SeededTransaction:
    reference: str
    currency: Currency
    counterparty: str
    direction: TransactionDirection
    amount: Decimal
    category: str
    balance_after: Decimal
    executed_at: datetime


def history_for(
    owner_id: UUID, closing_balances: dict[Currency, Decimal], now: datetime | None = None
) -> list[SeededTransaction]:
    """Replays the plan oldest first so each currency ends at its closing balance."""
    clock = now or datetime.now(UTC)
    ordered = sorted(
        enumerate(DEMO_HISTORY), key=lambda item: (item[1].executed_at(clock), item[0])
    )
    running = {currency: closing - _net(currency) for currency, closing in closing_balances.items()}
    seeded: list[SeededTransaction] = []
    for index, planned in ordered:
        if planned.currency not in running:
            continue
        running[planned.currency] += planned.signed_amount()
        seeded.append(
            SeededTransaction(
                reference=f"seed:{owner_id}:{index}",
                currency=planned.currency,
                counterparty=planned.counterparty,
                direction=planned.direction,
                amount=planned.amount,
                category=planned.category,
                balance_after=running[planned.currency],
                executed_at=planned.executed_at(clock),
            )
        )
    return seeded


def _net(currency: Currency) -> Decimal:
    return sum(
        (planned.signed_amount() for planned in DEMO_HISTORY if planned.currency is currency),
        Decimal(0),
    )
