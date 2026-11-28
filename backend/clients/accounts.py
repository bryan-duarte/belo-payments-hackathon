from typing import TYPE_CHECKING
from uuid import UUID

from contracts.accounts import AccountBalance
from contracts.money import Money

if TYPE_CHECKING:
    from modules.accounts.service import AccountsService


class AccountsClient:
    def __init__(self, service: "AccountsService") -> None:
        self._service = service

    async def balances(self, owner_id: UUID) -> list[AccountBalance]:
        return await self._service.balances(owner_id)

    async def balance(self, owner_id: UUID, account_id: str) -> Money:
        return await self._service.balance(owner_id, account_id)
