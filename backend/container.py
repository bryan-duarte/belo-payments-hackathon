from dataclasses import dataclass

from clients.accounts import AccountsClient
from clients.advisor import AdvisorClient
from clients.agent import AgentClient
from clients.auth import AuthClient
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
from core.config import GuardrailsSettings, Settings
from core.db import Checkpointers, Pools
from modules.accounts import AccountsService
from modules.advisor import AdvisorDependencies, AdvisorService, SuggestionsRepository
from modules.agent import AgentRepository, AgentRunDependencies, AgentRunLimits, AgentService
from modules.auth import AuthService, UsersRepository
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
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
    accounts: AccountsClient
    cards: CardsClient
    policy: PolicyClient
    payments: PaymentsClient
    agent: AgentClient
    advisor: AdvisorClient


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
    auth = AuthClient(auth_service)
    agent = AgentClient(agent_service)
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
    return Clients(
        auth=auth,
        llm=llm,
        prompts=prompts,
        guardrails=guardrails,
        realtime=realtime,
        events=events,
        memory=MemoryClient(MemoryService()),
        belo_gateway=belo_gateway,
        accounts=accounts,
        cards=cards,
        policy=policy,
        payments=payments,
        agent=agent,
        advisor=advisor,
    )


def _guardrail_backend(settings: GuardrailsSettings) -> GuardrailBackend:
    if settings.backend == "pass_through":
        return PassThroughBackend()
    return OpenAIDecisionsBackend.from_settings(settings)
