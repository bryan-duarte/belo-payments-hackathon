from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from contracts.belo import (
    BeloAccount,
    BeloCard,
    BeloTransaction,
    TransferOrder,
    TransferReceipt,
    TransferResult,
)

if TYPE_CHECKING:
    from modules.belo_gateway.service import BeloGatewayService


class BeloGatewayClient:
    def __init__(self, service: "BeloGatewayService") -> None:
        self._service = service

    async def list_accounts(self, owner_id: UUID) -> list[BeloAccount]:
        return await self._service.list_accounts(owner_id)

    async def get_account(self, owner_id: UUID, account_id: str) -> BeloAccount:
        return await self._service.get_account(owner_id, account_id)

    async def find_account(self, owner_id: UUID, account_id: str) -> BeloAccount | None:
        return await self._service.find_account(owner_id, account_id)

    async def transfer(self, owner_id: UUID, order: TransferOrder) -> TransferResult:
        return await self._service.transfer(owner_id, order)

    async def find_transfer(self, owner_id: UUID, reference: str) -> TransferReceipt | None:
        return await self._service.find_transfer(owner_id, reference)

    async def list_transactions(self, owner_id: UUID, since: datetime) -> list[BeloTransaction]:
        return await self._service.list_transactions(owner_id, since)

    async def list_cards(self, owner_id: UUID) -> list[BeloCard]:
        return await self._service.list_cards(owner_id)

    async def set_card_frozen(self, owner_id: UUID, card_id: str, frozen: bool) -> BeloCard:
        return await self._service.set_card_frozen(owner_id, card_id, frozen)
