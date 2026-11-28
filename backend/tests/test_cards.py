from uuid import UUID

from clients.belo_gateway import BeloGatewayClient
from core.db import Pools
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.cards import CardsService

DEMO_CARD_ID = "card-1"


async def test_freezing_a_frozen_card_is_idempotent(pools: Pools, owner_id: UUID) -> None:
    gateway = BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker))
    cards = CardsService(BeloGatewayClient(gateway))
    await cards.freeze(owner_id, DEMO_CARD_ID)
    refrozen = await cards.freeze(owner_id, DEMO_CARD_ID)
    unfrozen = await cards.unfreeze(owner_id, DEMO_CARD_ID)
    assert refrozen.frozen
    assert not unfrozen.frozen
