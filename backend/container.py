from dataclasses import dataclass
from datetime import timedelta
from functools import partial

from openai import AsyncOpenAI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from clients.accounts import AccountsClient
from clients.advisor import AdvisorClient
from clients.agent import AgentClient
from clients.audit import AuditClient
from clients.auth import AuthClient
from clients.belo_connection import BeloConnectionClient
from clients.belo_gateway import BeloGatewayClient
from clients.bill_intake import BillIntakeClient
from clients.calendar import CalendarClient
from clients.cards import CardsClient
from clients.decisions import DecisionsClient
from clients.demo_access import DemoAccessClient
from clients.demo_mode import DemoModeClient
from clients.events import EventsClient
from clients.financial_memory import FinancialMemoryClient
from clients.gmail import GmailClient
from clients.guardrails import GuardrailsClient
from clients.inbox import InboxClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.onboarding import OnboardingClient
from clients.payments import PaymentsClient
from clients.policy import PolicyClient
from clients.prompts import PromptsClient
from clients.realtime import RealtimeClient
from clients.statements import StatementsClient
from clients.webhooks import WebhooksClient
from clients.whatsapp import WhatsAppClient
from contracts.events import DomainEventType
from core.background import ExecutionRegistry
from core.config import (
    BeloSettings,
    DecisionsSettings,
    GuardrailsSettings,
    MemorySettings,
    Settings,
)
from core.db import Checkpointers, Pools, to_sync_dsn
from core.logging_config import get_logger
from modules.accounts import AccountsService
from modules.advisor import AdvisorDependencies, AdvisorService, SuggestionsRepository
from modules.agent import AgentRepository, AgentRunDependencies, AgentRunLimits, AgentService
from modules.audit import (
    AUDIT_SUBSCRIBER,
    AuditEvidence,
    AuditLedger,
    AuditOutboxRepository,
    AuditService,
)
from modules.auth import AuthService, UsersRepository
from modules.belo_gateway import (
    BeloConnectionService,
    BeloConnectionsRepository,
    BeloGatewayService,
    BeloOAuth,
    SimulatedBeloBackend,
    TokenCipher,
)
from modules.bill_intake import (
    BillIntakeDependencies,
    BillIntakeService,
    InboundMessagesRepository,
    MessageDocuments,
)
from modules.calendar import CalendarDependencies, CalendarRepository, CalendarService
from modules.cards import CardsService
from modules.decisions import DecisionsService
from modules.demo_access import DemoAccessService
from modules.demo_mode import (
    DemoAwareMailProvider,
    DemoMailbox,
    DemoModeDependencies,
    DemoModeService,
    demo_file,
)
from modules.events import EventBusService
from modules.financial_memory import (
    FinancialMemoryDependencies,
    FinancialMemoryRepository,
    FinancialMemoryService,
)
from modules.guardrails import (
    GuardrailBackend,
    GuardrailsService,
    OpenAIDecisionsBackend,
    PassThroughBackend,
)
from modules.inbox import InboxService
from modules.llm_gateway import LlmGatewayService
from modules.mail_gateway import ComposioSdk, GmailConnectionsRepository, GmailService
from modules.memory import (
    MemoryJudge,
    MemoryRepository,
    MemoryService,
    OffJudge,
    OpenAIDecisionsJudge,
)
from modules.onboarding import (
    Narrator,
    OnboardingDependencies,
    OnboardingRepository,
    OnboardingService,
)
from modules.payments import PaymentsRepository, PaymentsService
from modules.policy import PolicyRepository, PolicyService
from modules.prompts import PROMPTS, PromptsService
from modules.realtime import (
    InMemorySseBackend,
    PostgresNotifyBackend,
    RealtimeBackend,
    RealtimeService,
)
from modules.statements import (
    PdfMarkdownParser,
    StatementsDependencies,
    StatementsRepository,
    StatementsService,
)
from modules.webhooks import WebhooksRepository, WebhooksService
from modules.whatsapp_gateway import WhatsAppGatewayService, WhatsAppPhonesRepository
from scripts.seed_demo_bank import seed_bank_for, seed_persona_bank_for

logger = get_logger(__name__)


@dataclass(frozen=True)
class Clients:
    auth: AuthClient
    demo_access: DemoAccessClient
    demo_mode: DemoModeClient
    llm: LlmGatewayClient
    prompts: PromptsClient
    guardrails: GuardrailsClient
    decisions: DecisionsClient
    realtime: RealtimeClient
    events: EventsClient
    memory: MemoryClient
    belo_gateway: BeloGatewayClient
    belo_connection: BeloConnectionClient
    accounts: AccountsClient
    cards: CardsClient
    policy: PolicyClient
    payments: PaymentsClient
    agent: AgentClient
    advisor: AdvisorClient
    audit: AuditClient
    inbox: InboxClient
    webhooks: WebhooksClient
    whatsapp: WhatsAppClient
    gmail: GmailClient
    statements: StatementsClient
    financial_memory: FinancialMemoryClient
    calendar: CalendarClient
    onboarding: OnboardingClient
    bill_intake: BillIntakeClient


async def build_clients(
    settings: Settings, pools: Pools, checkpointers: Checkpointers, registry: ExecutionRegistry
) -> Clients:
    auth = AuthClient(AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt))
    demo_access = DemoAccessClient(
        DemoAccessService(
            settings.demo.open_signup,
            auth,
            seed_bank=partial(seed_bank_for, sessionmaker=pools.product.sessionmaker),
            demo_mode=settings.demo.mode_enabled,
            seed_demo_bank=partial(seed_persona_bank_for, sessionmaker=pools.product.sessionmaker),
        )
    )
    belo_gateway = BeloGatewayClient(
        BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
    )
    realtime = RealtimeClient(RealtimeService(_realtime_backend(settings, pools)))
    events = EventsClient(EventBusService(realtime))
    llm = LlmGatewayClient(LlmGatewayService(settings.llm))
    prompts = PromptsClient(PromptsService(PROMPTS))
    guardrails = GuardrailsClient(
        GuardrailsService(settings.guardrails, _guardrail_backend(settings.guardrails))
    )
    decisions = DecisionsClient(_decisions_service(settings.decisions, settings.guardrails))
    memory = MemoryClient(
        MemoryService(
            MemoryRepository(pools.agent.sessionmaker),
            _memory_judge(settings.memory, settings.guardrails),
            guardrails,
            llm,
            prompts,
            registry,
            settings.memory.recall_limit,
        )
    )
    gmail = GmailClient(
        GmailService(
            DemoAwareMailProvider(
                ComposioSdk(settings.composio),
                DemoMailbox(settings.belo.console_url),
                auth.is_demo,
            ),
            GmailConnectionsRepository(pools.product.sessionmaker),
            settings.composio,
            settings.onboarding.max_pdf_bytes,
        )
    )
    pdf_parser = PdfMarkdownParser(settings.pdf_parser)
    statements = StatementsClient(
        StatementsService(
            StatementsDependencies(
                repository=StatementsRepository(pools.product.sessionmaker),
                cipher=TokenCipher(settings.belo.token_key),
                gmail=gmail,
                decisions=decisions,
                guardrails=guardrails,
                llm=llm,
                prompts=prompts,
                events=events,
                parser=pdf_parser,
                registry=registry,
                max_pdf_bytes=settings.onboarding.max_pdf_bytes,
            )
        )
    )
    accounts = AccountsClient(AccountsService(belo_gateway, statements))
    policy = PolicyClient(PolicyService(PolicyRepository(pools.product.sessionmaker), events))
    payments_service = PaymentsService(
        PaymentsRepository(pools.product.sessionmaker),
        policy,
        accounts,
        belo_gateway,
        realtime,
        events,
        memory,
    )
    payments = PaymentsClient(payments_service)
    financial_memory = FinancialMemoryClient(
        FinancialMemoryService(
            FinancialMemoryDependencies(
                repository=FinancialMemoryRepository(pools.agent.sessionmaker),
                statements=statements,
                decisions=decisions,
                llm=llm,
                prompts=prompts,
                memory=memory,
                events=events,
                registry=registry,
            )
        )
    )
    calendar = CalendarClient(
        CalendarService(
            CalendarDependencies(
                repository=CalendarRepository(pools.product.sessionmaker),
                financial_memory=financial_memory,
                statements=statements,
                settings=settings.calendar,
            )
        )
    )
    agent_dependencies = AgentRunDependencies(
        repository=AgentRepository(pools.product.sessionmaker),
        realtime=realtime,
        events=events,
        llm=llm,
        prompts=prompts,
        payments=payments,
        accounts=accounts,
        policy=policy,
        memory=memory,
        financial_memory=financial_memory,
        calendar=calendar,
        gmail=gmail,
        statements=statements,
        checkpointer=checkpointers.agent,
        limits=AgentRunLimits(
            run_timeout_s=settings.agent.run_timeout_s,
            max_tool_calls=settings.agent.max_tool_calls,
            max_model_calls=settings.agent.max_model_calls,
        ),
        tavily=settings.tavily,
        belo_console_url=settings.belo.app_url,
    )
    agent = AgentClient(AgentService(agent_dependencies, guardrails, registry))
    cards = CardsClient(CardsService(belo_gateway))
    advisor = AdvisorClient(
        AdvisorService(
            AdvisorDependencies(
                repository=SuggestionsRepository(pools.product.sessionmaker),
                accounts=accounts,
                cards=cards,
                agent=agent,
                events=events,
                auth=auth,
            ),
            settings.advisor,
        )
    )
    audit = AuditClient(
        AuditService(
            AuditOutboxRepository(pools.product.sessionmaker),
            AuditLedger(pools.audit.sessionmaker),
            AuditEvidence(payments, agent, policy),
            settings.audit,
        )
    )
    events.subscribe(AUDIT_SUBSCRIBER, audit.capture)
    webhooks = WebhooksClient(
        WebhooksService(
            WebhooksRepository(pools.product.sessionmaker),
            settings.webhooks,
            console_url=settings.belo.console_url,
        )
    )
    events.subscribe("webhooks", webhooks.handle_event)
    events.subscribe(
        "calendar_paid_after_transfer",
        agent.settle_item_after_transfer,
        frozenset(
            {
                DomainEventType.OPERATION_PENDING_APPROVAL,
                DomainEventType.OPERATION_BLOCKED,
                DomainEventType.OPERATION_REJECTED,
                DomainEventType.OPERATION_EXECUTED,
            }
        ),
    )
    events.subscribe(
        "financial_memory",
        financial_memory.refresh_after_ingest,
        frozenset({DomainEventType.STATEMENT_INGESTED}),
    )
    calendar.bind_launcher(agent)
    whatsapp = WhatsAppClient(
        WhatsAppGatewayService(
            WhatsAppPhonesRepository(pools.product.sessionmaker),
            settings.kapso,
            settings.onboarding.max_pdf_bytes,
            console_url=settings.belo.console_url,
            is_demo_user=auth.is_demo,
            demo_document=demo_file,
        )
    )
    onboarding = OnboardingClient(
        OnboardingService(
            OnboardingDependencies(
                repository=OnboardingRepository(pools.product.sessionmaker),
                narrator=Narrator(llm, prompts, settings.onboarding.language),
                realtime=realtime,
                events=events,
                gmail=gmail,
                statements=statements,
                financial_memory=financial_memory,
                calendar=calendar,
                whatsapp=whatsapp,
                registry=registry,
                statement_months=settings.onboarding.statement_months,
                sandbox_number=settings.kapso.sandbox_display_number,
                is_demo_user=auth.is_demo,
            )
        )
    )
    whatsapp = WhatsAppClient(
        WhatsAppGatewayService(
            WhatsAppPhonesRepository(pools.product.sessionmaker),
            settings.kapso,
            settings.onboarding.max_pdf_bytes,
            console_url=settings.belo.console_url,
            is_demo_user=auth.is_demo,
            demo_document=demo_file,
        )
    )
    bill_intake = BillIntakeClient(
        BillIntakeService(
            BillIntakeDependencies(
                repository=InboundMessagesRepository(pools.product.sessionmaker),
                gmail=gmail,
                whatsapp=whatsapp,
                documents=MessageDocuments(gmail, whatsapp, pdf_parser),
                guardrails=guardrails,
                decisions=decisions,
                statements=statements,
                financial_memory=financial_memory,
                calendar=calendar,
                llm=llm,
                prompts=prompts,
                events=events,
                registry=registry,
            )
        )
    )
    inbox = InboxClient(InboxService(agent, payments, events, advisor, bill_intake, calendar))
    belo_connection = BeloConnectionClient(
        build_belo_connection_service(settings.belo, pools.product.sessionmaker)
    )
    demo_mode = DemoModeClient(
        DemoModeService(
            DemoModeDependencies(
                bill_intake=bill_intake,
                advisor=advisor,
                gmail=gmail,
                auth=auth,
                belo_connection=belo_connection,
                whatsapp=whatsapp,
                accounts=accounts,
                agent=agent,
                registry=registry,
            )
        )
    )
    demo_mode.subscribe(events)
    return Clients(
        auth=auth,
        demo_access=demo_access,
        demo_mode=demo_mode,
        llm=llm,
        prompts=prompts,
        guardrails=guardrails,
        decisions=decisions,
        realtime=realtime,
        events=events,
        memory=memory,
        belo_gateway=belo_gateway,
        belo_connection=belo_connection,
        accounts=accounts,
        cards=cards,
        policy=policy,
        payments=payments,
        agent=agent,
        advisor=advisor,
        audit=audit,
        inbox=inbox,
        webhooks=webhooks,
        whatsapp=whatsapp,
        gmail=gmail,
        statements=statements,
        financial_memory=financial_memory,
        calendar=calendar,
        onboarding=onboarding,
        bill_intake=bill_intake,
    )


def build_belo_connection_service(
    settings: BeloSettings, sessionmaker: async_sessionmaker[AsyncSession]
) -> BeloConnectionService:
    return BeloConnectionService(
        oauth=BeloOAuth(settings.mcp_url, settings.http_timeout_s),
        repository=BeloConnectionsRepository(sessionmaker, TokenCipher(settings.token_key)),
        redirect_uri=settings.callback_url,
        client_name=settings.client_name,
        operate_scopes=settings.operate_scopes,
        state_ttl=timedelta(seconds=settings.connect_state_ttl_s),
    )


def _guardrail_backend(settings: GuardrailsSettings) -> GuardrailBackend:
    if settings.backend == "pass_through":
        return PassThroughBackend()
    return OpenAIDecisionsBackend.from_settings(settings)


def _memory_judge(settings: MemorySettings, guardrails: GuardrailsSettings) -> MemoryJudge:
    api_key = _secret_text(settings.openai_api_key) or _secret_text(guardrails.openai_api_key)
    if settings.backend == "off" or not api_key:
        logger.warning("memory_judge_off", backend=settings.backend, has_key=bool(api_key))
        return OffJudge()
    return OpenAIDecisionsJudge.from_settings(settings, api_key)


def _decisions_service(
    settings: DecisionsSettings, guardrails: GuardrailsSettings
) -> DecisionsService:
    api_key = _secret_text(settings.openai_api_key) or _secret_text(guardrails.openai_api_key)
    if not api_key:
        logger.warning("decisions_off", has_key=False)
        return DecisionsService(None, settings.model)
    return DecisionsService(
        AsyncOpenAI(api_key=api_key, timeout=settings.timeout_s), settings.model
    )


def _secret_text(secret: SecretStr | None) -> str:
    return secret.get_secret_value().strip() if secret else ""


def _realtime_backend(settings: Settings, pools: Pools) -> RealtimeBackend:
    if settings.realtime.backend == "memory":
        return InMemorySseBackend()
    return PostgresNotifyBackend(
        pools.product.sessionmaker,
        listen_dsn=to_sync_dsn(settings.db.product_url),
        retention=timedelta(hours=settings.realtime.retention_hours),
    )
