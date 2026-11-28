from datetime import UTC, datetime, timedelta
from uuid import UUID

from clients.belo_gateway import BeloGatewayClient
from contracts.accounts import AccountBalance
from contracts.belo import BeloAccount, BeloTransaction
from contracts.money import Money


class AccountsService:
    def __init__(self, gateway: BeloGatewayClient) -> None:
        self._gateway = gateway

    async def balances(self, owner_id: UUID) -> list[AccountBalance]:
        accounts = await self._gateway.list_accounts(owner_id)
        return [_to_balance(account) for account in accounts]

    async def transactions(self, owner_id: UUID, days: int) -> list[BeloTransaction]:
        since = datetime.now(UTC) - timedelta(days=days)
        return await self._gateway.list_transactions(owner_id, since)

    async def find_balance(self, owner_id: UUID, account_id: str) -> Money | None:
        account = await self._gateway.find_account(owner_id, account_id)
        if account is None:
            return None
        return Money(amount=account.available, currency=account.currency)


def _to_balance(account: BeloAccount) -> AccountBalance:
    return AccountBalance(
        account_id=account.account_id, currency=account.currency, available=account.available
    )
