from uuid import UUID

from clients.belo_gateway import BeloGatewayClient
from contracts.belo import BeloCard
from contracts.cards import CardView


class CardsService:
    def __init__(self, gateway: BeloGatewayClient) -> None:
        self._gateway = gateway

    async def list_cards(self, owner_id: UUID) -> list[CardView]:
        cards = await self._gateway.list_cards(owner_id)
        return [_to_view(card) for card in cards]

    async def freeze(self, owner_id: UUID, card_id: str) -> CardView:
        return _to_view(await self._gateway.set_card_frozen(owner_id, card_id, frozen=True))

    async def unfreeze(self, owner_id: UUID, card_id: str) -> CardView:
        return _to_view(await self._gateway.set_card_frozen(owner_id, card_id, frozen=False))


def _to_view(card: BeloCard) -> CardView:
    return CardView(card_id=card.card_id, label=card.label, last4=card.last4, frozen=card.frozen)
