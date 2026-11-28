from dataclasses import dataclass

from clients.auth import AuthClient
from clients.belo_gateway import BeloGatewayClient
from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.prompts import PromptsClient
from clients.realtime import RealtimeClient
from core.background import ExecutionRegistry
from core.config import GuardrailsSettings, Settings
from core.db import Checkpointers, Pools
from modules.auth import AuthService, UsersRepository
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.guardrails import (
    GuardrailBackend,
    GuardrailsService,
    OpenAIDecisionsBackend,
    PassThroughBackend,
)
from modules.llm_gateway import LlmGatewayService
from modules.memory import MemoryService
from modules.prompts import PROMPTS, PromptsService
from modules.realtime import InMemorySseBackend, RealtimeService


@dataclass(frozen=True)
class Clients:
    auth: AuthClient
    llm: LlmGatewayClient
    prompts: PromptsClient
    guardrails: GuardrailsClient
    realtime: RealtimeClient
    memory: MemoryClient
    belo_gateway: BeloGatewayClient


async def build_clients(
    settings: Settings, pools: Pools, checkpointers: Checkpointers, registry: ExecutionRegistry
) -> Clients:
    auth_service = AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt)
    return Clients(
        auth=AuthClient(auth_service),
        llm=LlmGatewayClient(LlmGatewayService(settings.llm)),
        prompts=PromptsClient(PromptsService(PROMPTS)),
        guardrails=GuardrailsClient(
            GuardrailsService(settings.guardrails, _guardrail_backend(settings.guardrails))
        ),
        realtime=RealtimeClient(RealtimeService(InMemorySseBackend())),
        memory=MemoryClient(MemoryService()),
        belo_gateway=BeloGatewayClient(
            BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
        ),
    )


def _guardrail_backend(settings: GuardrailsSettings) -> GuardrailBackend:
    if settings.backend == "pass_through":
        return PassThroughBackend()
    return OpenAIDecisionsBackend.from_settings(settings)
