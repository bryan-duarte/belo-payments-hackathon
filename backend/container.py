from dataclasses import dataclass
from datetime import timedelta
from functools import partial

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from clients.accounts import AccountsClient
from clients.agent import AgentClient
from clients.auth import AuthClient
from clients.belo_connection import BeloConnectionClient
from clients.belo_gateway import BeloGatewayClient
from clients.cards import CardsClient
from clients.demo_access import DemoAccessClient
from clients.events import EventsClient
from clients.guardrails import GuardrailsClient
from clients.inbox import InboxClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.payments import PaymentsClient
from clients.policy import PolicyClient
from clients.prompts import PromptsClient
from clients.realtime import RealtimeClient
from core.background import ExecutionRegistry
from core.config import BeloSettings, GuardrailsSettings, Settings
from core.db import Checkpointers, Pools, to_sync_dsn
from modules.accounts import AccountsService
from modules.agent import AgentRepository, AgentRunDependencies, AgentRunLimits, AgentService
from modules.auth import AuthService, UsersRepository
from modules.belo_gateway import (
    BeloConnectionService,
    BeloConnectionsRepository,
    BeloGatewayService,
    BeloOAuth,
    SimulatedBeloBackend,
    TokenCipher,
)
from modules.cards import CardsService
from modules.demo_access import DemoAccessService
from modules.events import EventBusService
from modules.guardrails import (
    GuardrailBackend,
    GuardrailsService,
    OpenAIDecisionsBackend,
    PassThroughBackend,
)
from modules.inbox import InboxService, NoSuggestions
from modules.llm_gateway import LlmGatewayService
from modules.memory import MemoryService
from modules.payments import PaymentsRepository, PaymentsService
from modules.policy import PolicyRepository, PolicyService
from modules.prompts import PROMPTS, PromptsService
from modules.realtime import (
    InMemorySseBackend,
    PostgresNotifyBackend,
    RealtimeBackend,
    RealtimeService,
)
from scripts.seed_demo_bank import seed_bank_for


@dataclass(frozen=True)
class Clients:
    auth: AuthClient
    demo_access: DemoAccessClient
    llm: LlmGatewayClient
    prompts: PromptsClient
    guardrails: GuardrailsClient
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
    inbox: InboxClient


async def build_clients(
    settings: Settings, pools: Pools, checkpointers: Checkpointers, registry: ExecutionRegistry
) -> Clients:
    auth = AuthClient(AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt))
    demo_access = DemoAccessClient(
        DemoAccessService(
            settings.demo.open_signup,
            auth,
            seed_bank=partial(seed_bank_for, sessionmaker=pools.product.sessionmaker),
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
    accounts = AccountsClient(AccountsService(belo_gateway))
    policy = PolicyClient(PolicyService(PolicyRepository(pools.product.sessionmaker), events))
    payments_service = PaymentsService(
        PaymentsRepository(pools.product.sessionmaker),
        policy,
        accounts,
        belo_gateway,
        realtime,
        events,
    )
    payments = PaymentsClient(payments_service)
    agent_dependencies = AgentRunDependencies(
        repository=AgentRepository(pools.product.sessionmaker),
        realtime=realtime,
        events=events,
        llm=llm,
        prompts=prompts,
        payments=payments,
        accounts=accounts,
        policy=policy,
        checkpointer=checkpointers.agent,
        limits=AgentRunLimits(
            run_timeout_s=settings.agent.run_timeout_s,
            max_tool_calls=settings.agent.max_tool_calls,
            max_model_calls=settings.agent.max_model_calls,
        ),
    )
    agent = AgentClient(AgentService(agent_dependencies, guardrails, registry))
    inbox = InboxClient(InboxService(agent, payments, events, NoSuggestions()))
    return Clients(
        auth=auth,
        demo_access=demo_access,
        llm=llm,
        prompts=prompts,
        guardrails=guardrails,
        realtime=realtime,
        events=events,
        memory=MemoryClient(MemoryService()),
        belo_gateway=belo_gateway,
        belo_connection=BeloConnectionClient(
            build_belo_connection_service(settings.belo, pools.product.sessionmaker)
        ),
        accounts=accounts,
        cards=CardsClient(CardsService(belo_gateway)),
        policy=policy,
        payments=payments,
        agent=agent,
        inbox=inbox,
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


def _realtime_backend(settings: Settings, pools: Pools) -> RealtimeBackend:
    if settings.realtime.backend == "memory":
        return InMemorySseBackend()
    return PostgresNotifyBackend(
        pools.product.sessionmaker,
        listen_dsn=to_sync_dsn(settings.db.product_url),
        retention=timedelta(hours=settings.realtime.retention_hours),
    )
