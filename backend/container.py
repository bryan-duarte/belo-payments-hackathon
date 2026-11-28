from dataclasses import dataclass

from clients.auth import AuthClient
from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from core.background import ExecutionRegistry
from core.config import Settings
from core.db import Checkpointers, Pools
from modules.auth import AuthService, UsersRepository
from modules.llm_gateway import LlmGatewayService
from modules.prompts import PROMPTS, PromptsService


@dataclass(frozen=True)
class Clients:
    auth: AuthClient
    llm: LlmGatewayClient
    prompts: PromptsClient


async def build_clients(
    settings: Settings, pools: Pools, checkpointers: Checkpointers, registry: ExecutionRegistry
) -> Clients:
    auth_service = AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt)
    return Clients(
        auth=AuthClient(auth_service),
        llm=LlmGatewayClient(LlmGatewayService(settings.llm)),
        prompts=PromptsClient(PromptsService(PROMPTS)),
    )
