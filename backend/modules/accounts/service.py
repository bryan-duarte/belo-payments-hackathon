import asyncio
from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from clients.belo_gateway import BeloGatewayClient
from clients.statements import StatementsClient
from contracts.accounts import STATEMENT_ACCOUNT_PREFIX, AccountBalance, statement_account_id
from contracts.belo import BeloAccount, BeloTransaction
from contracts.money import Money
from contracts.statements import StatementTransaction

STATEMENT_ROW_TIME = time(12, 0, tzinfo=UTC)


class AccountsService:
    def __init__(self, gateway: BeloGatewayClient, statements: StatementsClient) -> None:
        self._gateway = gateway
        self._statements = statements

    async def balances(self, owner_id: UUID) -> list[AccountBalance]:
        accounts = await self._gateway.list_accounts(owner_id)
        return [_to_balance(account) for account in accounts]

    async def transactions(self, owner_id: UUID, days: int) -> list[BeloTransaction]:
        """Belo history plus the card statement rows, newest first."""
        since = datetime.now(UTC) - timedelta(days=days)
        belo_rows, statement_rows = await asyncio.gather(
            self._gateway.list_transactions(owner_id, since),
            self._statements.transactions_since(owner_id, since.date()),
        )
        merged = [*belo_rows, *(_from_statement(row) for row in statement_rows)]
        return sorted(merged, key=lambda transaction: transaction.executed_at, reverse=True)

    async def find_balance(self, owner_id: UUID, account_id: str) -> Money | None:
        account = await self._gateway.find_account(owner_id, account_id)
        if account is None:
            return None
        return Money(amount=account.available, currency=account.currency)


def _to_balance(account: BeloAccount) -> AccountBalance:
    return AccountBalance(
        account_id=account.account_id, currency=account.currency, available=account.available
    )


def _from_statement(row: StatementTransaction) -> BeloTransaction:
    return BeloTransaction(
        transaction_id=f"{STATEMENT_ACCOUNT_PREFIX}:{row.id}",
        account_id=statement_account_id(row.bank_slug, row.card_last4),
        counterparty=row.description,
        direction=row.direction,
        amount=row.amount,
        category=None,
        balance_after=None,
        executed_at=datetime.combine(row.posted_at, STATEMENT_ROW_TIME),
    )
