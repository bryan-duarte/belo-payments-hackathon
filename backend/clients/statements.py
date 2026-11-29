from datetime import date
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import SecretStr

from contracts.statements import (
    BankProfileView,
    ExternalTransaction,
    PasswordHint,
    SenderPasswordHint,
    StatementDetail,
    StatementEmail,
    StatementPdf,
    StatementProgressHandler,
    StatementSource,
    StatementTransaction,
    StatementView,
    TransactionQuery,
    TransactionSearch,
)

if TYPE_CHECKING:
    from modules.statements.service import StatementsService


class StatementsClient:
    def __init__(self, service: "StatementsService") -> None:
        self._service = service

    async def ensure_banks(self, owner_id: UUID, names: list[str]) -> list[BankProfileView]:
        return await self._service.ensure_banks(owner_id, names)

    def bank_slug(self, bank_name: str) -> str:
        return self._service.bank_slug(bank_name)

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

    async def save_password(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[UUID]:
        return await self._service.save_password(owner_id, bank_slug, password)

    async def check_upload_limits(
        self, owner_id: UUID, bank_names: list[str], file_count: int
    ) -> None:
        await self._service.check_upload_limits(owner_id, bank_names, file_count)

    async def store_upload(
        self, owner_id: UUID, bank_slug: str, pdf: bytes, filename: str
    ) -> StatementView:
        return await self._service.store_upload(owner_id, bank_slug, pdf, filename)

    async def try_password(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[StatementView] | None:
        return await self._service.try_password(owner_id, bank_slug, password)

    async def hint_for(self, owner_id: UUID, bank_slug: str) -> PasswordHint:
        return await self._service.hint_for(owner_id, bank_slug)

    async def password_hints(self, owner_id: UUID, bank_slug: str) -> list[SenderPasswordHint]:
        return await self._service.password_hints(owner_id, bank_slug)

    async def list_statements(self, owner_id: UUID) -> list[StatementView]:
        return await self._service.list_statements(owner_id)

    async def transactions_since(self, owner_id: UUID, since: date) -> list[StatementTransaction]:
        return await self._service.transactions_since(owner_id, since)

    async def ingest_bytes(
        self,
        owner_id: UUID,
        bank_slug: str,
        pdf: bytes,
        filename: str,
        source: StatementSource,
        source_ref: str | None = None,
    ) -> StatementView:
        return await self._service.ingest_bytes(
            owner_id, bank_slug, pdf, filename, source, source_ref
        )

    async def upload(
        self, owner_id: UUID, bank_slug: str, pdf: bytes, filename: str
    ) -> StatementView:
        return await self._service.upload(owner_id, bank_slug, pdf, filename)

    async def retry(self, owner_id: UUID, statement_id: UUID) -> StatementView:
        return await self._service.retry(owner_id, statement_id)

    async def delete_password(self, owner_id: UUID, bank_slug: str) -> None:
        await self._service.delete_password(owner_id, bank_slug)

    async def sweep_unfinished(self) -> int:
        return await self._service.sweep_unfinished()

    async def statement_detail(self, owner_id: UUID, statement_id: UUID) -> StatementDetail:
        return await self._service.statement_detail(owner_id, statement_id)

    async def statement_pdf(self, owner_id: UUID, statement_id: UUID) -> StatementPdf:
        return await self._service.statement_pdf(owner_id, statement_id)

    async def search_transactions(
        self, owner_id: UUID, query: TransactionQuery
    ) -> TransactionSearch:
        return await self._service.search_transactions(owner_id, query)

    async def record_external(
        self, owner_id: UUID, bank_slug: str, rows: list[ExternalTransaction]
    ) -> int:
        return await self._service.record_external(owner_id, bank_slug, rows)
