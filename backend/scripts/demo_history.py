"""Sixty days of believable Belo account history for every seeded demo owner.

`DEMO_HISTORY` is for the @nickname judge accounts, which have no statements. The plan is
deterministic so the proactive advisor and the risk score always find the same things to talk
about: monthly salary and rent, weekly groceries, recurring subscriptions, a Netflix charge
billed twice in one day, and one unknown USD merchant two days ago.

`PERSONA_HISTORY` is for demo-mode accounts, whose statements belong to the persona Camila
Rojas (modules/demo_mode/persona.py). Her bills and subscriptions are on her bank cards, so her
Belo account only shows top-ups, transfers to people and providers, and yield: nothing that
contradicts the statements.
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


JUMBO_AMOUNTS_CLP = ("58250", "71120", "63300", "68990")
LIDER_AMOUNTS_CLP = ("47900", "52780", "45450", "54210")
UBER_AMOUNTS_CLP = ("6850", "8420", "7190", "9030", "6400", "7760")

DEMO_HISTORY: tuple[PlannedTransaction, ...] = (
    *_monthly((58, 28), Currency.CLP, "Andes Consultores SpA", CREDIT, "1450000", "income"),
    *_monthly((57, 27), Currency.CLP, "Arriendo depto Providencia", DEBIT, "680000", "rent"),
    *_monthly((50, 20), Currency.CLP, "Smart Fit", DEBIT, "22990", "subscriptions"),
    *_monthly((55, 25), Currency.CLP, "Enel", DEBIT, "38500", "utilities"),
    *_monthly((52, 22), Currency.CLP, "Aguas Andinas", DEBIT, "21400", "utilities"),
    *_monthly((49, 19), Currency.CLP, "Metrogas", DEBIT, "24900", "utilities"),
    *_monthly((48, 18), Currency.CLP, "Entel", DEBIT, "19990", "utilities"),
    *(
        PlannedTransaction(day, Currency.CLP, "Jumbo", DEBIT, Decimal(amount), "groceries")
        for day, amount in zip((56, 42, 28, 14), JUMBO_AMOUNTS_CLP, strict=True)
    ),
    *(
        PlannedTransaction(day, Currency.CLP, "Lider", DEBIT, Decimal(amount), "groceries")
        for day, amount in zip((49, 35, 21, 7), LIDER_AMOUNTS_CLP, strict=True)
    ),
    *(
        PlannedTransaction(day, Currency.CLP, "Uber", DEBIT, Decimal(amount), "transport")
        for day, amount in zip((53, 44, 33, 22, 12, 5), UBER_AMOUNTS_CLP, strict=True)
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


PERSONA_HISTORY: tuple[PlannedTransaction, ...] = (
    *_monthly((56, 26), Currency.CLP, "Carga desde Banco Falabella", CREDIT, "350000", "transfer"),
    PlannedTransaction(
        44, Currency.CLP, "Transferencia a Francisca Rojas", DEBIT, Decimal("25000"), "transfer"
    ),
    PlannedTransaction(
        15, Currency.CLP, "Transferencia a Francisca Rojas", DEBIT, Decimal("30000"), "transfer"
    ),
    # The previous bills of the two providers whose new bills the rules pay by themselves.
    PlannedTransaction(28, Currency.CLP, "Lucía Morales", DEBIT, Decimal("38000"), "services"),
    PlannedTransaction(
        14, Currency.CLP, "Centro Psicológico Alma", DEBIT, Decimal("45000"), "services"
    ),
    PlannedTransaction(38, Currency.USD, "Compra de USD con CLP", CREDIT, Decimal("100"), "fx"),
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
    owner_id: UUID,
    closing_balances: dict[Currency, Decimal],
    now: datetime | None = None,
    plan: tuple[PlannedTransaction, ...] = DEMO_HISTORY,
) -> list[SeededTransaction]:
    """Replays the plan oldest first so each currency ends at its closing balance."""
    clock = now or datetime.now(UTC)
    ordered = sorted(enumerate(plan), key=lambda item: (item[1].executed_at(clock), item[0]))
    running = {
        currency: closing - _net(currency, plan) for currency, closing in closing_balances.items()
    }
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


def _net(currency: Currency, plan: tuple[PlannedTransaction, ...]) -> Decimal:
    return sum(
        (planned.signed_amount() for planned in plan if planned.currency is currency),
        Decimal(0),
    )
