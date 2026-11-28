from collections.abc import Iterable
from datetime import date
from uuid import UUID

from clients.statements import StatementsClient
from contracts.statements import StatementTransaction


class FakeStatementsService:
    """Only the read the accounts history needs: the stored card statement rows."""

    def __init__(self, rows: Iterable[StatementTransaction]) -> None:
        self._rows = list(rows)

    async def transactions_since(self, owner_id: UUID, since: date) -> list[StatementTransaction]:
        return [row for row in self._rows if row.posted_at >= since]


def statements_client(rows: Iterable[StatementTransaction] = ()) -> StatementsClient:
    return StatementsClient(FakeStatementsService(rows))  # type: ignore[arg-type]
