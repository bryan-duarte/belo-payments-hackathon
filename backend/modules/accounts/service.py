import asyncio
from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from clients.belo_gateway import BeloGatewayClient
from clients.statements import StatementsClient
from contracts.accounts import STATEMENT_ACCOUNT_PREFIX, AccountBalance, statement_account_id
from contracts.belo import BeloAccount, BeloTransaction
from contracts.money import Money
from contracts.statements import (
    BELO_BANK_SLUG,
    ExternalTransaction,
    StatementTransaction,
    TransactionSource,
)
from core.logging_config import get_logger

logger = get_logger(__name__)

STATEMENT_ROW_TIME = time(12, 0, tzinfo=UTC)
BELO_HISTORY_DAYS = 365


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

    async def sync_belo_history(self, owner_id: UUID, days: int = BELO_HISTORY_DAYS) -> int:
        """Copy Belo account movements into the user's ledger, tagged with source belo.

        Best effort: when Belo cannot be reached, the ledger keeps what it already has.
        """
        since = datetime.now(UTC) - timedelta(days=days)
        try:
            belo_rows = await self._gateway.list_transactions(owner_id, since)
        except Exception as error:
            logger.warning("belo_history_sync_skipped", owner_id=str(owner_id), error=error)
            return 0
        return await self._statements.record_external(
            owner_id, BELO_BANK_SLUG, [_to_external(row) for row in belo_rows]
        )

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


def _to_external(row: BeloTransaction) -> ExternalTransaction:
    return ExternalTransaction(
        source=TransactionSource.BELO,
        source_ref=row.transaction_id,
        account_ref=row.account_id,
        posted_at=row.executed_at.date(),
        description=row.counterparty,
        amount=Money(amount=abs(row.amount.amount), currency=row.amount.currency),
        direction=row.direction,
        category=row.category,
    )
