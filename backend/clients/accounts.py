from typing import TYPE_CHECKING
from uuid import UUID

from contracts.accounts import AccountBalance
from contracts.belo import BeloTransaction
from contracts.money import Money

if TYPE_CHECKING:
    from modules.accounts.service import AccountsService


class AccountsClient:
    def __init__(self, service: "AccountsService") -> None:
        self._service = service

    async def balances(self, owner_id: UUID) -> list[AccountBalance]:
        return await self._service.balances(owner_id)

    async def transactions(self, owner_id: UUID, days: int) -> list[BeloTransaction]:
        return await self._service.transactions(owner_id, days)

    async def find_balance(self, owner_id: UUID, account_id: str) -> Money | None:
        return await self._service.find_balance(owner_id, account_id)

    async def sync_belo_history(self, owner_id: UUID) -> int:
        return await self._service.sync_belo_history(owner_id)
