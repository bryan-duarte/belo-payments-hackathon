from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from clients.accounts import AccountsClient
from clients.agent import AgentClient
from clients.auth import AuthClient
from clients.belo_connection import BeloConnectionClient
from clients.belo_gateway import BeloGatewayClient
from clients.cards import CardsClient
from clients.events import EventsClient
from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.payments import PaymentsClient
from clients.policy import PolicyClient
from clients.prompts import PromptsClient
from clients.realtime import RealtimeClient
from core.background import ExecutionRegistry
from core.config import BeloSettings, GuardrailsSettings, Settings
from core.db import Checkpointers, Pools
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
from modules.events import EventBusService
from modules.guardrails import (
    GuardrailBackend,
    GuardrailsService,
    OpenAIDecisionsBackend,
    PassThroughBackend,
)
from modules.llm_gateway import LlmGatewayService
from modules.memory import MemoryService
from modules.payments import PaymentsRepository, PaymentsService
from modules.policy import PolicyRepository, PolicyService
from modules.prompts import PROMPTS, PromptsService
from modules.realtime import InMemorySseBackend, RealtimeService


@dataclass(frozen=True)
class Clients:
    auth: AuthClient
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


async def build_clients(
    settings: Settings, pools: Pools, checkpointers: Checkpointers, registry: ExecutionRegistry
) -> Clients:
    auth_service = AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt)
    belo_gateway = BeloGatewayClient(
        BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
    )
    realtime = RealtimeClient(RealtimeService(InMemorySseBackend()))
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
    agent_service = AgentService(agent_dependencies, guardrails, registry)
    return Clients(
        auth=AuthClient(auth_service),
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
        agent=AgentClient(agent_service),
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
