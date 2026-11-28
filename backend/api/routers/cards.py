from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.cards import CardView

cards_router = APIRouter(prefix="/cards", tags=["cards"])


@cards_router.get("")
async def list_cards(user: CurrentUserDep, clients: ClientsDep) -> list[CardView]:
    return await clients.cards.list_cards(user.user_id)


@cards_router.post("/{card_id}/freeze")
async def freeze_card(card_id: str, user: CurrentUserDep, clients: ClientsDep) -> CardView:
    return await clients.cards.freeze(user.user_id, card_id)


@cards_router.post("/{card_id}/unfreeze")
async def unfreeze_card(card_id: str, user: CurrentUserDep, clients: ClientsDep) -> CardView:
    return await clients.cards.unfreeze(user.user_id, card_id)
