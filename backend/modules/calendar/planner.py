"""Profile and statements to calendar item drafts. Pure: the service stores them."""

from dataclasses import dataclass
from datetime import date

from contracts.calendar import CalendarItemDraft, CalendarItemKind
from contracts.financial_memory import FinancialProfile, MerchantSpend, SubscriptionView
from contracts.money import Money
from contracts.statements import StatementStatus, StatementView
from modules.calendar.rules import (
    CADENCE_DAYS,
    first_subscription_check,
    next_charge,
    planned_pay_date,
    research_frequency_days,
    run_time,
)

DISCOUNT_WORTHY = 0.6
COUNTRY = "Chile"
PLANNER_SOURCE = "planner"
MAX_ROLLS = 60


@dataclass(frozen=True)
class PlanSettings:
    today: date
    timezone: str
    research_max_items: int
    pay_buffer_days: int


def plan_drafts(
    profile: FinancialProfile, statements: list[StatementView], settings: PlanSettings
) -> list[CalendarItemDraft]:
    banks = {bank.slug: bank.display_name for bank in profile.banks}
    subscription_research = [
        _subscription_research(subscription, profile, settings)
        for subscription in profile.subscriptions
        if subscription.discount_worthy >= DISCOUNT_WORTHY
    ]
    researched = {draft.subject_key for draft in subscription_research}
    worthy = sorted(
        (
            merchant
            for merchant in profile.top_merchants
            if merchant.discount_worthy >= DISCOUNT_WORTHY
            and merchant.subject_key not in researched
        ),
        key=lambda merchant: merchant.monthly_amount.amount,
        reverse=True,
    )[: settings.research_max_items]
    return [
        *(_subscription(subscription, settings.today) for subscription in profile.subscriptions),
        *subscription_research,
        *(_merchant_research(merchant, profile, settings) for merchant in worthy),
        *(
            _card_statement(statement, banks, profile.salary_day, settings)
            for statement in statements
            if _is_payable(statement, settings.today)
        ),
    ]


def research_query(
    merchant: str, spend_category: str | None, profile: FinancialProfile
) -> dict[str, object]:
    return {
        "merchant": merchant,
        "spend_category": spend_category,
        "banks": [bank.display_name for bank in profile.banks],
        "cards": profile.cards,
        "country": COUNTRY,
    }


def upcoming_charge(subscription: SubscriptionView, today: date) -> date:
    """The first expected charge on or after today: a charge already past rolls forward."""
    charge = subscription.expected_next
    for _ in range(MAX_ROLLS):
        if charge >= today:
            return charge
        charge = next_charge(charge, subscription.cadence)
    return charge


def _subscription(subscription: SubscriptionView, today: date) -> CalendarItemDraft:
    """Information only: a subscription never gets a pay action."""
    return CalendarItemDraft(
        kind=CalendarItemKind.SUBSCRIPTION,
        title=f"Cargo de {subscription.display}",
        subject_key=subscription.subject_key,
        payee=subscription.display,
        amount=subscription.amount,
        due_date=upcoming_charge(subscription, today),
        frequency_days=CADENCE_DAYS[subscription.cadence],
        source=PLANNER_SOURCE,
        fingerprint=f"subscription#{subscription.subject_key}",
        details={
            "cadence": subscription.cadence.value,
            "bank_slug": subscription.bank_slug,
            "card_last4": subscription.card_last4,
        },
    )


def _subscription_research(
    subscription: SubscriptionView, profile: FinancialProfile, settings: PlanSettings
) -> CalendarItemDraft:
    """Look for a cheaper plan 5 days before each charge."""
    check = first_subscription_check(upcoming_charge(subscription, settings.today), settings.today)
    return CalendarItemDraft(
        kind=CalendarItemKind.RESEARCH,
        title=f"Buscar un plan más barato de {subscription.display}",
        subject_key=subscription.subject_key,
        next_run_at=run_time(check, settings.timezone),
        frequency_days=CADENCE_DAYS[subscription.cadence],
        source=PLANNER_SOURCE,
        fingerprint=f"research#{subscription.subject_key}",
        details={"query": research_query(subscription.display, None, profile)},
    )


def _merchant_research(
    merchant: MerchantSpend, profile: FinancialProfile, settings: PlanSettings
) -> CalendarItemDraft:
    return CalendarItemDraft(
        kind=CalendarItemKind.RESEARCH,
        title=f"Promos para {merchant.display}",
        subject_key=merchant.subject_key,
        next_run_at=run_time(settings.today, settings.timezone),
        frequency_days=research_frequency_days(merchant.median_gap_days, None),
        source=PLANNER_SOURCE,
        fingerprint=f"research#{merchant.subject_key}",
        details={
            "query": research_query(merchant.display, merchant.spend_category, profile),
            "monthly_amount": merchant.monthly_amount.model_dump(mode="json"),
        },
    )


def _is_payable(statement: StatementView, today: date) -> bool:
    return (
        statement.status is StatementStatus.EXTRACTED
        and statement.due_date is not None
        and statement.due_date >= today
        and statement.total_due is not None
    )


def _card_statement(
    statement: StatementView,
    banks: dict[str, str],
    salary_day: int | None,
    settings: PlanSettings,
) -> CalendarItemDraft:
    due = statement.due_date or settings.today
    planned = planned_pay_date(due, settings.today, salary_day, settings.pay_buffer_days)
    bank = banks.get(statement.bank_slug, statement.bank_slug.upper())
    card = f" terminada en {statement.card_last4}" if statement.card_last4 else ""
    return CalendarItemDraft(
        kind=CalendarItemKind.CARD_STATEMENT,
        title=f"Pagar la tarjeta {bank}{card}",
        payee=bank,
        amount=statement.total_due,
        due_date=due,
        planned_date=planned,
        # Belo cannot pay a credit card, so the item is a reminder with no agent run.
        next_run_at=None,
        source=PLANNER_SOURCE,
        source_ref=str(statement.id),
        fingerprint=_card_statement_fingerprint(statement, due),
        details={
            "statement_id": str(statement.id),
            "bank_slug": statement.bank_slug,
            "card_last4": statement.card_last4,
            "minimum_due": _money_json(statement.minimum_due),
        },
    )


def _card_statement_fingerprint(statement: StatementView, due: date) -> str:
    """The bill, not the upload: a copy of the same statement lands on the same item."""
    total = statement.total_due
    total_key = f"{total.amount}{total.currency.value}" if total else ""
    return f"card_statement#{statement.bank_slug}#{statement.card_last4 or ''}#{due}#{total_key}"


def _money_json(money: Money | None) -> dict[str, object] | None:
    return money.model_dump(mode="json") if money else None
