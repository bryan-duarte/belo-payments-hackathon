from datetime import date
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import SecretStr

from contracts.statements import (
    BankProfileView,
    PasswordHint,
    StatementEmail,
    StatementProgressHandler,
    StatementTransaction,
    StatementView,
)

if TYPE_CHECKING:
    from modules.statements.service import StatementsService


class StatementsClient:
    def __init__(self, service: "StatementsService") -> None:
        self._service = service

    async def ensure_banks(self, owner_id: UUID, names: list[str]) -> list[BankProfileView]:
        return await self._service.ensure_banks(owner_id, names)

    async def banks(self, owner_id: UUID) -> list[BankProfileView]:
        return await self._service.banks(owner_id)

    async def discover(self, owner_id: UUID, bank_slug: str, months: int) -> list[StatementEmail]:
        return await self._service.discover(owner_id, bank_slug, months)

    async def register(self, owner_id: UUID, emails: list[StatementEmail]) -> list[StatementView]:
        return await self._service.register(owner_id, emails)

    async def ingest(
        self,
        owner_id: UUID,
        statement_ids: list[UUID],
        on_progress: StatementProgressHandler | None = None,
    ) -> list[StatementView]:
        return await self._service.ingest(owner_id, statement_ids, on_progress)

    async def submit_password(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[StatementView]:
        return await self._service.submit_password(owner_id, bank_slug, password)

    async def hint_for(self, owner_id: UUID, bank_slug: str) -> PasswordHint:
        return await self._service.hint_for(owner_id, bank_slug)

    async def list_statements(self, owner_id: UUID) -> list[StatementView]:
        return await self._service.list_statements(owner_id)

    async def transactions_since(self, owner_id: UUID, since: date) -> list[StatementTransaction]:
        return await self._service.transactions_since(owner_id, since)
