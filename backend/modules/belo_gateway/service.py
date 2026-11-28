from uuid import UUID

from contracts.belo import BeloAccount, BeloCard, TransferOrder, TransferReceipt
from modules.belo_gateway.port import BeloBackend


class BeloGatewayService:
    def __init__(self, backend: BeloBackend) -> None:
        self._backend = backend

    async def list_accounts(self, owner_id: UUID) -> list[BeloAccount]:
        return await self._backend.list_accounts(owner_id)

    async def get_account(self, owner_id: UUID, account_id: str) -> BeloAccount:
        return await self._backend.get_account(owner_id, account_id)

    async def transfer(self, owner_id: UUID, order: TransferOrder) -> TransferReceipt:
        return await self._backend.transfer(owner_id, order)

    async def list_cards(self, owner_id: UUID) -> list[BeloCard]:
        return await self._backend.list_cards(owner_id)

    async def set_card_frozen(self, owner_id: UUID, card_id: str, frozen: bool) -> BeloCard:
        return await self._backend.set_card_frozen(owner_id, card_id, frozen)
