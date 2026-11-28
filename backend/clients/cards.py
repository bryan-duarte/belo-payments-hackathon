from typing import TYPE_CHECKING
from uuid import UUID

from contracts.cards import CardView

if TYPE_CHECKING:
    from modules.cards.service import CardsService


class CardsClient:
    def __init__(self, service: "CardsService") -> None:
        self._service = service

    async def list_cards(self, owner_id: UUID) -> list[CardView]:
        return await self._service.list_cards(owner_id)

    async def freeze(self, owner_id: UUID, card_id: str) -> CardView:
        return await self._service.freeze(owner_id, card_id)

    async def unfreeze(self, owner_id: UUID, card_id: str) -> CardView:
        return await self._service.unfreeze(owner_id, card_id)
