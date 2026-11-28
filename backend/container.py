from dataclasses import dataclass

from core.background import ExecutionRegistry
from core.config import Settings
from core.db import Checkpointers, Pools


@dataclass(frozen=True)
class Clients:
    pass


async def build_clients(
    settings: Settings, pools: Pools, checkpointers: Checkpointers, registry: ExecutionRegistry
) -> Clients:
    return Clients()
