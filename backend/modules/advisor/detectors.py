"""Deterministic detectors that turn account history into suggestions.

Every detector is a pure function of a `ScanContext`, so the same history always yields the
same findings and the same fingerprints. Detectors only describe what they found and what the
user could do about it; nothing here executes an action.
"""

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from statistics import median

from contracts.accounts import AccountBalance, is_statement_account
from contracts.advisor import (
    SuggestionAction,
    SuggestionActionKind,
    SuggestionDraft,
    SuggestionKind,
    SuggestionSeverity,
)
from contracts.belo import BeloTransaction, TransactionDirection
from contracts.cards import CardView
from contracts.money import Currency, Money
from core.category_labels import category_label
from core.money_format import format_money

UNKNOWN_CATEGORY = "unknown"
SUBSCRIPTIONS_CATEGORY = "subscriptions"
SPANISH_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


@dataclass(frozen=True)
class DetectorTuning:
    duplicate_window: timedelta = timedelta(hours=24)
    new_merchant_days: int = 7
    unusual_amount_factor: Decimal = Decimal(3)
    recurring_min_days: int = 25
    recurring_max_days: int = 35
    upcoming_bill_days: int = 7
    min_subscriptions_for_review: int = 3
    min_charges_at_old_price: int = 2
    price_increase_recent_days: int = 120


@dataclass(frozen=True)
class ScanContext:
    now: datetime
    transactions: list[BeloTransaction]
    balances: list[AccountBalance]
    cards: list[CardView]
    tuning: DetectorTuning = DetectorTuning()
    history: list[BeloTransaction] | None = None
    """A longer history than `transactions`, for the detectors that compare months."""

    def debits(self) -> list[BeloTransaction]:
        return _debits(self.transactions)

    def history_debits(self) -> list[BeloTransaction]:
        return _debits(self.transactions if self.history is None else self.history)

    def active_card(self) -> CardView | None:
        return next((card for card in self.cards if not card.frozen), None)

    def available(self, account_id: str) -> Money | None:
        for balance in self.balances:
            if balance.account_id == account_id:
                return Money(amount=balance.available, currency=balance.currency)
        return None


@dataclass(frozen=True)
class RecurringCharge:
    counterparty: str
    account_id: str
    category: str | None
    amount: Money
    occurrences: list[BeloTransaction]
    next_due: datetime


Detector = Callable[[ScanContext], list[SuggestionDraft]]


def detect_duplicate_charges(context: ScanContext) -> list[SuggestionDraft]:
    groups: dict[tuple[str, Currency, Decimal], list[BeloTransaction]] = defaultdict(list)
    for debit in context.debits():
        groups[(debit.counterparty, debit.amount.currency, debit.amount.amount)].append(debit)
    drafts: list[SuggestionDraft] = []
    for charges in groups.values():
        for earlier, later in zip(charges, charges[1:], strict=False):
            if later.executed_at - earlier.executed_at > context.tuning.duplicate_window:
                continue
            drafts.append(_duplicate_draft(earlier, later))
    return drafts


def detect_unknown_merchants(context: ScanContext) -> list[SuggestionDraft]:
    debits = context.debits()
    seen_count: dict[str, int] = defaultdict(int)
    for transaction in context.transactions:
        seen_count[transaction.counterparty] += 1
    cutoffs = _recent_cutoffs(context)
    drafts: list[SuggestionDraft] = []
    for debit in debits:
        if debit.executed_at < cutoffs[debit.account_id] or seen_count[debit.counterparty] > 1:
            continue
        typical = _typical_debit(debits, debit)
        is_unusual = typical is not None and (
            debit.amount.amount >= typical * context.tuning.unusual_amount_factor
        )
        if debit.category == UNKNOWN_CATEGORY or is_unusual:
            drafts.append(_unknown_merchant_draft(context, debit, typical))
    return drafts


def detect_upcoming_bills(context: ScanContext) -> list[SuggestionDraft]:
    horizon = context.now + timedelta(days=context.tuning.upcoming_bill_days)
    return [
        _upcoming_bill_draft(context, charge)
        for charge in recurring_charges(context)
        if context.now < charge.next_due <= horizon and _is_payable_bill(charge)
    ]


def detect_subscriptions_review(context: ScanContext) -> list[SuggestionDraft]:
    by_currency: dict[Currency, list[RecurringCharge]] = defaultdict(list)
    for charge in recurring_charges(context):
        if charge.category == SUBSCRIPTIONS_CATEGORY:
            by_currency[charge.amount.currency].append(charge)
    return [
        _subscriptions_draft(context, currency, charges)
        for currency, charges in sorted(by_currency.items())
        if len(charges) >= context.tuning.min_subscriptions_for_review
    ]


def detect_price_increases(context: ScanContext) -> list[SuggestionDraft]:
    """A fixed monthly charge that now costs more, such as a streaming plan that went up."""
    recent_cutoff = context.now - timedelta(days=context.tuning.price_increase_recent_days)
    drafts: list[SuggestionDraft] = []
    for charge in _recurring(context.history_debits(), context.tuning):
        amounts = [occurrence.amount.amount for occurrence in charge.occurrences]
        first_new = len(amounts) - 1
        while first_new > 0 and amounts[first_new - 1] == amounts[-1]:
            first_new -= 1
        old_prices = amounts[:first_new]
        is_fixed_old_price = len(old_prices) >= context.tuning.min_charges_at_old_price and (
            len(set(old_prices)) == 1
        )
        raised_on = charge.occurrences[first_new]
        if is_fixed_old_price and amounts[-1] > old_prices[-1]:
            if raised_on.executed_at >= recent_cutoff:
                drafts.append(_price_increase_draft(charge, old_prices[-1], raised_on))
    return drafts


def detect_foreign_currency_charges(context: ScanContext) -> list[SuggestionDraft]:
    """A monthly charge billed in another currency than the rest of the card or account."""
    debits = context.history_debits()
    main_currency = {
        account_id: currencies.most_common(1)[0][0]
        for account_id, currencies in _currencies_by_account(debits).items()
    }
    return [
        _foreign_currency_draft(charge, main_currency[charge.account_id])
        for charge in _recurring(debits, context.tuning)
        if charge.amount.currency is not main_currency[charge.account_id]
    ]


DETECTORS: tuple[Detector, ...] = (
    detect_duplicate_charges,
    detect_unknown_merchants,
    detect_upcoming_bills,
    detect_subscriptions_review,
    detect_price_increases,
    detect_foreign_currency_charges,
)


def run_detectors(
    context: ScanContext, detectors: Iterable[Detector] = DETECTORS
) -> list[SuggestionDraft]:
    return [draft for detector in detectors for draft in detector(context)]


def recurring_charges(context: ScanContext) -> list[RecurringCharge]:
    """Debits to the same counterparty roughly once a month, same-day repeats collapsed."""
    return _recurring(context.debits(), context.tuning)


def _recurring(debits: list[BeloTransaction], tuning: DetectorTuning) -> list[RecurringCharge]:
    groups: dict[tuple[str, str, Currency], list[BeloTransaction]] = defaultdict(list)
    for debit in debits:
        groups[(debit.account_id, debit.counterparty, debit.amount.currency)].append(debit)
    charges: list[RecurringCharge] = []
    for occurrences in groups.values():
        distinct = _collapse_repeats(occurrences, tuning.duplicate_window)
        if len(distinct) < 2:
            continue
        gaps = [later.executed_at - earlier.executed_at for earlier, later in _pairs(distinct)]
        if not all(_is_monthly_gap(gap, tuning) for gap in gaps):
            continue
        last = distinct[-1]
        average_gap = sum(gaps, timedelta()) / len(gaps)
        charges.append(
            RecurringCharge(
                counterparty=last.counterparty,
                account_id=last.account_id,
                category=last.category,
                amount=last.amount,
                occurrences=distinct,
                next_due=last.executed_at + average_gap,
            )
        )
    return sorted(charges, key=lambda charge: charge.next_due)


def _duplicate_draft(earlier: BeloTransaction, later: BeloTransaction) -> SuggestionDraft:
    amount = format_money(later.amount)
    day = _day(later.executed_at)
    gap = _minutes(later.executed_at - earlier.executed_at)
    return SuggestionDraft(
        kind=SuggestionKind.DUPLICATE_CHARGE,
        severity=SuggestionSeverity.WARNING,
        fingerprint=f"duplicate_charge:{later.transaction_id}",
        title=f"{later.counterparty} te cobró dos veces",
        insight=(
            f"{later.counterparty} te cobró {amount} dos veces el {day}, con {gap} de diferencia. "
            "Probablemente uno de los cobros está duplicado y puedes pedir que te lo devuelvan."
        ),
        action=SuggestionAction(
            kind=SuggestionActionKind.AGENT_RUN,
            label=f"Pedir a {later.counterparty} un reembolso",
            instruction=(
                f"Redacta una solicitud de reembolso a {later.counterparty} por el cobro duplicado "
                f"de {amount} del {day}, movimiento {later.transaction_id}. "
                f"Motivo: cobro doble, con {gap} de diferencia."
            ),
        ),
        evidence=[earlier.transaction_id, later.transaction_id],
    )


def _unknown_merchant_draft(
    context: ScanContext, debit: BeloTransaction, typical: Decimal | None
) -> SuggestionDraft:
    amount = format_money(debit.amount)
    reason = (
        f"cerca de {(debit.amount.amount / typical).quantize(Decimal(1))} veces tu pago "
        f"habitual en {debit.amount.currency.value}"
        if typical
        else "un comercio al que nunca le habías pagado"
    )
    action = _freeze_action(context, debit, "Lo reconozco")
    return SuggestionDraft(
        kind=SuggestionKind.UNKNOWN_MERCHANT,
        severity=SuggestionSeverity.HIGH,
        fingerprint=f"unknown_merchant:{debit.transaction_id}",
        title=f"Cobro no reconocido de {amount}",
        insight=(
            f"{debit.counterparty} te cobró {amount} el {_day(debit.executed_at)}. Es la primera "
            f"vez que le pagas, y es {reason}. Si no lo reconoces, congela la tarjeta ahora y "
            "desconoce el cobro."
        ),
        action=action,
        evidence=[debit.transaction_id],
    )


def _upcoming_bill_draft(context: ScanContext, charge: RecurringCharge) -> SuggestionDraft:
    amount = format_money(charge.amount)
    due = _day(charge.next_due)
    days_left = max((charge.next_due - context.now).days, 0)
    when = "mañana" if days_left <= 1 else f"en unos {days_left} días"
    available = context.available(charge.account_id)
    fingerprint = (
        f"upcoming_bill:{charge.counterparty}:{charge.amount.currency.value}:"
        f"{charge.next_due.date().isoformat()}"
    )
    evidence = [occurrence.transaction_id for occurrence in charge.occurrences]
    if available is not None and available.amount < charge.amount.amount:
        shortfall = Money(
            amount=charge.amount.amount - available.amount, currency=charge.amount.currency
        )
        return SuggestionDraft(
            kind=SuggestionKind.UPCOMING_BILL,
            severity=SuggestionSeverity.HIGH,
            fingerprint=fingerprint,
            title=f"No te alcanza para {charge.counterparty} ({amount})",
            insight=(
                f"Sueles pagarle {amount} a {charge.counterparty} cada mes. El próximo pago vence "
                f"{when} ({due}), pero tu cuenta {charge.account_id} tiene "
                f"{format_money(available)}. Te faltan {format_money(shortfall)}."
            ),
            action=_acknowledge("Voy a cargar saldo"),
            evidence=evidence,
        )
    return SuggestionDraft(
        kind=SuggestionKind.UPCOMING_BILL,
        severity=SuggestionSeverity.INFO,
        fingerprint=fingerprint,
        title=f"{charge.counterparty} ({amount}) vence {when}",
        insight=(
            f"Le pagaste {amount} a {charge.counterparty} cada mes durante los últimos "
            f"{len(charge.occurrences)} meses. El próximo pago vence cerca del {due}. "
            "Puedo pagarlo ahora, dentro de tus reglas."
        ),
        action=SuggestionAction(
            kind=SuggestionActionKind.AGENT_RUN,
            label=f"Pagar {amount} ahora",
            instruction=(
                f"Paga {amount} a {charge.counterparty} desde la cuenta {charge.account_id}. "
                f"Motivo: {_bill_label(charge)} mensual que vence el {due}."
            ),
        ),
        evidence=evidence,
    )


def _subscriptions_draft(
    context: ScanContext, currency: Currency, charges: list[RecurringCharge]
) -> SuggestionDraft:
    total = Money(amount=sum((c.amount.amount for c in charges), Decimal(0)), currency=currency)
    names = ", ".join(
        f"{c.counterparty} ({format_money(c.amount)})"
        for c in sorted(charges, key=lambda c: c.amount.amount, reverse=True)
    )
    return SuggestionDraft(
        kind=SuggestionKind.SUBSCRIPTIONS_REVIEW,
        severity=SuggestionSeverity.INFO,
        fingerprint=f"subscriptions_review:{currency.value}:{context.now:%Y-%m}",
        title=f"{len(charges)} suscripciones te cuestan {format_money(total)} al mes",
        insight=f"Tus suscripciones recurrentes son {names}. Cancela las que ya no uses.",
        action=_acknowledge("Revisado"),
        evidence=[c.occurrences[-1].transaction_id for c in charges],
    )


def _price_increase_draft(
    charge: RecurringCharge, old_price: Decimal, raised_on: BeloTransaction
) -> SuggestionDraft:
    currency = charge.amount.currency
    old = format_money(Money(amount=old_price, currency=currency))
    new = format_money(charge.amount)
    percent = ((charge.amount.amount - old_price) / old_price * 100).quantize(Decimal(1))
    return SuggestionDraft(
        kind=SuggestionKind.PRICE_INCREASE,
        severity=SuggestionSeverity.WARNING,
        fingerprint=(
            f"price_increase:{charge.account_id}:{charge.counterparty}:{currency.value}:"
            f"{charge.amount.amount.normalize()}"
        ),
        title=f"{charge.counterparty} subió de {old} a {new}",
        insight=(
            f"Desde el {_day(raised_on.executed_at)}, {charge.counterparty} te cobra {new} al "
            f"mes, un {percent}% más que los {old} que pagabas antes. Revisa si todavía te "
            "conviene ese plan."
        ),
        action=_acknowledge("Revisado"),
        evidence=[occurrence.transaction_id for occurrence in charge.occurrences],
    )


def _foreign_currency_draft(charge: RecurringCharge, main_currency: Currency) -> SuggestionDraft:
    amount = format_money(charge.amount)
    currency = charge.amount.currency.value
    return SuggestionDraft(
        kind=SuggestionKind.FOREIGN_CURRENCY_CHARGE,
        severity=SuggestionSeverity.INFO,
        fingerprint=f"foreign_currency_charge:{charge.account_id}:{charge.counterparty}:{currency}",
        title=f"{charge.counterparty} te cobra {amount} al mes",
        insight=(
            f"Este cobro mensual viene en {currency}, mientras el resto de esa tarjeta o cuenta "
            f"está en {main_currency.value}. Lo que pagas en {main_currency.value} cambia con el "
            "tipo de cambio de cada mes, y el banco puede sumar una comisión."
        ),
        action=_acknowledge("Revisado"),
        evidence=[occurrence.transaction_id for occurrence in charge.occurrences],
    )


def _debits(transactions: list[BeloTransaction]) -> list[BeloTransaction]:
    ordered = sorted(transactions, key=lambda t: t.executed_at)
    return [t for t in ordered if t.direction is TransactionDirection.DEBIT]


def _recent_cutoffs(context: ScanContext) -> dict[str, datetime]:
    """How far back a charge counts as new, per account.

    A card statement arrives only after its period closes, so for its rows "recent" means the
    last days before its latest movement, not the last days before today.
    """
    window = timedelta(days=context.tuning.new_merchant_days)
    latest: dict[str, datetime] = {}
    for transaction in context.transactions:
        account, moment = transaction.account_id, transaction.executed_at
        if is_statement_account(account):
            latest[account] = max(latest.get(account, moment), moment)
    cutoffs: dict[str, datetime] = defaultdict(lambda: context.now - window)
    for account, last_seen in latest.items():
        cutoffs[account] = min(context.now, last_seen) - window
    return cutoffs


def _currencies_by_account(debits: list[BeloTransaction]) -> dict[str, Counter[Currency]]:
    counts: dict[str, Counter[Currency]] = defaultdict(Counter)
    for debit in debits:
        counts[debit.account_id][debit.amount.currency] += 1
    return counts


def _is_payable_bill(charge: RecurringCharge) -> bool:
    """Subscriptions are information only, and the bank charges a statement card by itself."""
    is_subscription = charge.category == SUBSCRIPTIONS_CATEGORY
    return not is_subscription and not is_statement_account(charge.account_id)


def _freeze_action(
    context: ScanContext, transaction: BeloTransaction, fallback_label: str
) -> SuggestionAction:
    """Offer to freeze the Belo card only for a Belo charge; a bank card is out of reach."""
    card = context.active_card()
    if card is None or is_statement_account(transaction.account_id):
        return _acknowledge(fallback_label)
    return SuggestionAction(
        kind=SuggestionActionKind.FREEZE_CARD,
        label=f"Congelar {card.label} •{card.last4}",
        card_id=card.card_id,
    )


def _typical_debit(debits: list[BeloTransaction], excluded: BeloTransaction) -> Decimal | None:
    amounts = [
        d.amount.amount
        for d in debits
        if d.amount.currency is excluded.amount.currency
        and d.transaction_id != excluded.transaction_id
    ]
    return Decimal(median(amounts)) if amounts else None


def _collapse_repeats(
    occurrences: list[BeloTransaction], window: timedelta
) -> list[BeloTransaction]:
    distinct: list[BeloTransaction] = []
    for occurrence in occurrences:
        if distinct and occurrence.executed_at - distinct[-1].executed_at <= window:
            continue
        distinct.append(occurrence)
    return distinct


def _pairs(items: list[BeloTransaction]) -> Iterable[tuple[BeloTransaction, BeloTransaction]]:
    return zip(items, items[1:], strict=False)


def _is_monthly_gap(gap: timedelta, tuning: DetectorTuning) -> bool:
    return (
        timedelta(days=tuning.recurring_min_days)
        <= gap
        <= timedelta(days=tuning.recurring_max_days)
    )


def _acknowledge(label: str) -> SuggestionAction:
    return SuggestionAction(kind=SuggestionActionKind.ACKNOWLEDGE, label=label)


def _bill_label(charge: RecurringCharge) -> str:
    return category_label(charge.category) if charge.category else "cuenta"


def _day(moment: datetime) -> str:
    return f"{moment.day} de {SPANISH_MONTHS[moment.month - 1]}"


def _minutes(gap: timedelta) -> str:
    minutes = max(int(gap.total_seconds() // 60), 1)
    return f"{minutes} minuto{'s' if minutes != 1 else ''}"
