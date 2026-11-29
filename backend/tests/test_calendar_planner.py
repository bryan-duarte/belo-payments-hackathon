from datetime import date
from decimal import Decimal
from uuid import uuid4

from contracts.calendar import CalendarItemKind
from contracts.financial_memory import (
    Cadence,
    FinancialProfile,
    MerchantSpend,
    SubscriptionView,
)
from contracts.money import Currency, Money
from contracts.statements import BankRef, StatementSource, StatementStatus, StatementView
from modules.calendar.planner import PlanSettings, plan_drafts

TODAY = date(2026, 11, 20)
SETTINGS = PlanSettings(TODAY, "America/Santiago", research_max_items=6, pay_buffer_days=2)


def _clp(amount: int) -> Money:
    return Money(amount=Decimal(amount), currency=Currency.CLP)


def profile() -> FinancialProfile:
    return FinancialProfile(
        banks=[
            BankRef(slug="bci", display_name="BCI"),
            BankRef(slug="falabella", display_name="Falabella"),
        ],
        cards=["1234"],
        subscriptions=[
            SubscriptionView(
                subject_key="netflix_com",
                display="Netflix.com",
                amount=_clp(7990),
                cadence=Cadence.MONTHLY,
                expected_next=date(2026, 12, 3),
                bank_slug="bci",
                card_last4="1234",
                discount_worthy=0.8,
            )
        ],
        top_merchants=[
            MerchantSpend(
                subject_key="mcdonalds",
                display="McDonald's",
                spend_category="fast_food",
                monthly_amount=_clp(32_000),
                visits_per_month=5,
                median_gap_days=5,
                discount_worthy=0.9,
            ),
            MerchantSpend(
                subject_key="enel",
                display="Enel",
                spend_category="utilities",
                monthly_amount=_clp(40_000),
                visits_per_month=1,
                median_gap_days=30,
                discount_worthy=0.1,
            ),
        ],
        category_shares={},
        salary_day=25,
        facts=[],
        recent_events=[],
    )


def statement() -> StatementView:
    return StatementView(
        id=uuid4(),
        bank_slug="bci",
        status=StatementStatus.EXTRACTED,
        source=StatementSource.GMAIL,
        filename="estado.pdf",
        period_end=date(2026, 11, 10),
        due_date=date(2026, 12, 5),
        total_due=_clp(350_000),
        minimum_due=_clp(35_000),
        card_last4="1234",
        transaction_count=40,
        error=None,
    )


def test_netflix_mcdonalds_and_a_bci_statement() -> None:
    drafts = plan_drafts(profile(), [statement()], SETTINGS)
    kinds = [draft.kind for draft in drafts]
    assert kinds.count(CalendarItemKind.SUBSCRIPTION) == 1
    assert kinds.count(CalendarItemKind.RESEARCH) == 2
    assert kinds.count(CalendarItemKind.CARD_STATEMENT) == 1
    [card] = [d for d in drafts if d.kind is CalendarItemKind.CARD_STATEMENT]
    assert card.planned_date == date(2026, 11, 25)
    assert card.next_run_at is not None and card.next_run_at.hour == 9


def test_the_planned_items_read_in_spanish() -> None:
    drafts = plan_drafts(profile(), [statement()], SETTINGS)

    assert sorted(draft.title for draft in drafts) == [
        "Buscar un plan más barato de Netflix.com",
        "Cargo de Netflix.com",
        "Pagar la tarjeta BCI terminada en 1234",
        "Promos para McDonald's",
    ]


def test_the_research_query_holds_the_banks() -> None:
    drafts = plan_drafts(profile(), [], SETTINGS)
    [mcdonalds] = [d for d in drafts if d.subject_key == "mcdonalds"]
    assert mcdonalds.details["query"] == {
        "merchant": "McDonald's",
        "spend_category": "fast_food",
        "banks": ["BCI", "Falabella"],
        "cards": ["1234"],
        "country": "Chile",
    }
    assert mcdonalds.frequency_days == 7


def test_a_subscription_research_runs_five_days_before_the_charge() -> None:
    drafts = plan_drafts(profile(), [], SETTINGS)
    [netflix] = [d for d in drafts if d.fingerprint == "research#netflix_com"]
    assert netflix.next_run_at is not None and netflix.next_run_at.date() == date(2026, 11, 28)
