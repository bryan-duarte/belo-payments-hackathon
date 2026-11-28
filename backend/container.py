from dataclasses import dataclass

from pydantic import SecretStr

from clients.accounts import AccountsClient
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
from core.config import GuardrailsSettings, MemorySettings, Settings
from core.db import Checkpointers, Pools
from core.logging_config import get_logger
from modules.accounts import AccountsService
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
from modules.memory import (
    MemoryJudge,
    MemoryRepository,
    MemoryService,
    OffJudge,
    OpenAIDecisionsJudge,
)
from modules.payments import PaymentsRepository, PaymentsService
from modules.policy import PolicyRepository, PolicyService
from modules.prompts import PROMPTS, PromptsService
from modules.realtime import InMemorySseBackend, RealtimeService

logger = get_logger(__name__)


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
    memory = MemoryClient(
        MemoryService(
            MemoryRepository(pools.agent.sessionmaker),
            _memory_judge(settings.memory, settings.guardrails),
            llm,
            prompts,
            registry,
            settings.memory.recall_limit,
        )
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
        memory,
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
        memory=memory,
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
        memory=memory,
        belo_gateway=belo_gateway,
        accounts=accounts,
        cards=CardsClient(CardsService(belo_gateway)),
        policy=policy,
        payments=payments,
        agent=AgentClient(agent_service),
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


def _secret_text(secret: SecretStr | None) -> str:
    return secret.get_secret_value().strip() if secret else ""
