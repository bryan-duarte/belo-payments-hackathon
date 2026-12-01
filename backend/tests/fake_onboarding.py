import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from clients.calendar import CalendarClient
from clients.financial_memory import FinancialMemoryClient
from clients.gmail import GmailClient
from clients.prompts import PromptsClient
from clients.realtime import RealtimeClient
from clients.statements import StatementsClient
from clients.whatsapp import WhatsAppClient
from contracts.calendar import CalendarItem
from contracts.financial_memory import FinancialProfile, GenerationMode, GenerationReport
from contracts.gmail import GmailConnectionState, GmailConnectionStatus
from contracts.onboarding import OnboardingMessage
from contracts.whatsapp import WhatsAppState
from core.background import ExecutionRegistry
from core.db import Pools
from modules.onboarding import (
    Narrator,
    OnboardingDependencies,
    OnboardingRepository,
    OnboardingService,
)
from modules.prompts import PROMPTS, PromptsService
from modules.realtime import InMemorySseBackend, RealtimeService
from tests.event_recorder import EventRecorder
from tests.fake_statement_pipeline import StatementPipeline, build_pipeline
from tests.test_calendar_planner import profile

SANDBOX_NUMBER = "+56 9 0000 0000"
SETTLE_TIMEOUT_SECONDS = 5


class OfflineLlm:
    """The LLM key is missing: every call fails, so the narrator uses its templates."""

    async def extract(self, *args: object, **kwargs: object) -> object:
        raise RuntimeError("no anthropic api key")


@dataclass
class FakeGmail:
    status_value: GmailConnectionStatus = GmailConnectionStatus.ACTIVE

    async def status(self, owner_id: UUID) -> GmailConnectionState:
        is_active = self.status_value is GmailConnectionStatus.ACTIVE
        return GmailConnectionState(
            status=self.status_value,
            email_address="ana@example.cl" if is_active else None,
            connected_at=datetime.now(UTC) if is_active else None,
        )


@dataclass
class FakeFinancialMemory:
    failures_left: int = 0
    generated: list[GenerationMode] = field(default_factory=list)

    async def generate(self, owner_id: UUID, mode: GenerationMode) -> GenerationReport:
        if self.failures_left:
            self.failures_left -= 1
            raise RuntimeError("memory database is down")
        self.generated.append(mode)
        return GenerationReport(
            mode=mode,
            transactions=2,
            merchants_classified=2,
            facts_new=3,
            facts_updated=0,
            facts_retired=0,
            events_new=0,
        )

    async def profile(self, owner_id: UUID) -> FinancialProfile:
        return profile()


class FakeCalendar:
    async def plan(self, owner_id: UUID) -> list[CalendarItem]:
        return []


@dataclass
class FakeWhatsApp:
    phones: dict[UUID, str] = field(default_factory=dict)

    async def register(self, owner_id: UUID, phone: str) -> WhatsAppState:
        self.phones[owner_id] = phone
        return WhatsAppState(phone=phone, sandbox_display_number=SANDBOX_NUMBER)


@dataclass
class OnboardingRig:
    service: OnboardingService
    repository: OnboardingRepository
    pipeline: StatementPipeline
    gmail: FakeGmail
    memory: FakeFinancialMemory
    whatsapp: FakeWhatsApp
    events: EventRecorder
    realtime: RealtimeClient

    async def settled(self, owner_id: UUID) -> OnboardingMessage:
        """Wait until the background step posts the next open form."""
        async with asyncio.timeout(SETTLE_TIMEOUT_SECONDS):
            while True:
                open_form = await self.repository.open_form(owner_id)
                if open_form is not None:
                    return open_form
                await asyncio.sleep(0.02)


def build_rig(
    pools: Pools, sandbox_number: str = SANDBOX_NUMBER, is_demo: bool = False
) -> OnboardingRig:
    repository = OnboardingRepository(pools.product.sessionmaker)
    pipeline = build_pipeline(pools)
    gmail, memory, whatsapp = FakeGmail(), FakeFinancialMemory(), FakeWhatsApp()
    realtime = RealtimeClient(RealtimeService(InMemorySseBackend()))
    events = EventRecorder(realtime)
    prompts = PromptsClient(PromptsService(PROMPTS))
    service = OnboardingService(
        OnboardingDependencies(
            repository=repository,
            narrator=Narrator(OfflineLlm(), prompts, "es"),  # type: ignore[arg-type]
            realtime=realtime,
            events=events.client,
            gmail=GmailClient(gmail),  # type: ignore[arg-type]
            statements=StatementsClient(pipeline.service),
            financial_memory=FinancialMemoryClient(memory),  # type: ignore[arg-type]
            calendar=CalendarClient(FakeCalendar()),  # type: ignore[arg-type]
            whatsapp=WhatsAppClient(whatsapp),  # type: ignore[arg-type]
            registry=ExecutionRegistry(),
            statement_months=12,
            sandbox_number=sandbox_number,
            is_demo_user=lambda owner_id: _answer(is_demo),
        )
    )
    return OnboardingRig(service, repository, pipeline, gmail, memory, whatsapp, events, realtime)


async def _answer(value: bool) -> bool:
    return value
