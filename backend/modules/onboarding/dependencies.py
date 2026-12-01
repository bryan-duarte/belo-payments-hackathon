from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

from clients.calendar import CalendarClient
from clients.events import EventsClient
from clients.financial_memory import FinancialMemoryClient
from clients.gmail import GmailClient
from clients.realtime import RealtimeClient
from clients.statements import StatementsClient
from clients.whatsapp import WhatsAppClient
from core.background import ExecutionRegistry
from modules.onboarding.narrator import Narrator
from modules.onboarding.repository import OnboardingRepository


@dataclass(frozen=True)
class OnboardingDependencies:
    repository: OnboardingRepository
    narrator: Narrator
    realtime: RealtimeClient
    events: EventsClient
    gmail: GmailClient
    statements: StatementsClient
    financial_memory: FinancialMemoryClient
    calendar: CalendarClient
    whatsapp: WhatsAppClient
    registry: ExecutionRegistry
    statement_months: int
    sandbox_number: str
    is_demo_user: Callable[[UUID], Awaitable[bool]] | None = None
