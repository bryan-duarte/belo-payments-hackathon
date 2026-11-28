from dataclasses import dataclass

from core.config import Settings


@dataclass(frozen=True)
class Clients:
    pass


async def build_clients(settings: Settings) -> Clients:
    return Clients()
