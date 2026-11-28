from dataclasses import dataclass

from clients.auth import AuthClient
from core.background import ExecutionRegistry
from core.config import Settings
from core.db import Checkpointers, Pools
from modules.auth import AuthService, UsersRepository


@dataclass(frozen=True)
class Clients:
    auth: AuthClient


async def build_clients(
    settings: Settings, pools: Pools, checkpointers: Checkpointers, registry: ExecutionRegistry
) -> Clients:
    auth_service = AuthService(UsersRepository(pools.product.sessionmaker), settings.jwt)
    return Clients(auth=AuthClient(auth_service))
