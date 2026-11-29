import hashlib
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from itertools import batched
from uuid import UUID

from sqlalchemy import ColumnElement, case, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.belo import TransactionDirection
from contracts.money import Currency, Money
from contracts.statements import (
    WORKING_STATUSES,
    BankRef,
    DescriptionTotal,
    ExternalTransaction,
    LedgerTransaction,
    SenderPasswordHint,
    SourceCount,
    StatementSource,
    StatementStatus,
    StatementTransaction,
    StatementView,
    TransactionQuery,
    TransactionSearch,
    TransactionSource,
    TransactionTotal,
)
from modules.statements.models import (
    BankProfileRow,
    LedgerTransactionRow,
    PasswordHintRow,
    StatementRow,
)

TRANSACTION_INSERT_CHUNK = 300
TOP_DESCRIPTIONS = 10
RESTART_ERROR = "restart"


@dataclass(frozen=True)
class StoredBank:
    owner_id: UUID
    slug: str
    display_name: str
    password_enc: str | None
    password_hint: str | None
    password_format: str | None


@dataclass(frozen=True)
class StoredStatement:
    id: UUID
    owner_id: UUID
    bank_slug: str
    source: StatementSource
    source_ref: str
    filename: str
    attachment_id: str | None
    status: StatementStatus
    pdf_enc: str | None


@dataclass(frozen=True)
class NewStatement:
    owner_id: UUID
    bank_slug: str
    source: StatementSource
    source_ref: str
    filename: str
    attachment_id: str | None
    received_at: datetime | None
    sender: str | None = None


@dataclass(frozen=True)
class StatementHeader:
    card_last4: str | None
    period_start: date | None
    period_end: date | None
    due_date: date | None
    currency: Currency
    total_due: Decimal | None
    minimum_due: Decimal | None


@dataclass(frozen=True)
class StatementRecord:
    view: StatementView
    period_start: date | None
    received_at: datetime | None
    has_pdf: bool


@dataclass(frozen=True)
class NewTransaction:
    posted_at: date
    description: str
    amount: Decimal
    currency: Currency
    direction: TransactionDirection
    installment: str | None
    fingerprint: str


class StatementsRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def ensure_banks(self, owner_id: UUID, banks: list[BankRef]) -> None:
        if not banks:
            return
        statement = (
            insert(BankProfileRow)
            .values(
                [
                    {"owner_id": owner_id, "slug": bank.slug, "display_name": bank.display_name}
                    for bank in banks
                ]
            )
            .on_conflict_do_nothing(index_elements=["owner_id", "slug"])
        )
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()

    async def list_banks(self, owner_id: UUID) -> list[StoredBank]:
        statement = (
            select(BankProfileRow)
            .where(BankProfileRow.owner_id == owner_id)
            .order_by(BankProfileRow.created_at, BankProfileRow.slug)
        )
        async with self._sessionmaker() as session:
            return [_stored_bank(row) for row in await session.scalars(statement)]

    async def get_bank(self, owner_id: UUID, slug: str) -> StoredBank | None:
        async with self._sessionmaker() as session:
            row = await session.get(BankProfileRow, (owner_id, slug))
            return _stored_bank(row) if row is not None else None

    async def set_password(self, owner_id: UUID, slug: str, password_enc: str | None) -> None:
        await self._update_bank(owner_id, slug, {"password_enc": password_enc})

    async def set_hint(
        self, owner_id: UUID, slug: str, rule: str | None, expected_format: str | None
    ) -> None:
        await self._update_bank(
            owner_id, slug, {"password_hint": rule, "password_format": expected_format}
        )

    async def save_sender_hints(
        self, owner_id: UUID, slug: str, hints: list[SenderPasswordHint]
    ) -> None:
        """Replace what each sender said; senders that said nothing this time are kept."""
        if not hints:
            return
        rows = [
            {
                "owner_id": owner_id,
                "bank_slug": slug,
                "sender": hint.sender,
                "sender_name": hint.sender_name,
                "rule": hint.rule,
                "expected_format": hint.expected_format,
            }
            for hint in hints
        ]
        statement = insert(PasswordHintRow).values(rows)
        statement = statement.on_conflict_do_update(
            index_elements=["owner_id", "bank_slug", "sender"],
            set_={
                "sender_name": statement.excluded.sender_name,
                "rule": statement.excluded.rule,
                "expected_format": statement.excluded.expected_format,
                "updated_at": func.now(),
            },
        )
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()

    async def sender_hints(
        self, owner_id: UUID, slug: str | None = None
    ) -> dict[str, list[SenderPasswordHint]]:
        """Each bank's sender hints, newest first, keyed by bank slug."""
        statement = select(PasswordHintRow).where(PasswordHintRow.owner_id == owner_id)
        if slug is not None:
            statement = statement.where(PasswordHintRow.bank_slug == slug)
        statement = statement.order_by(PasswordHintRow.updated_at.desc(), PasswordHintRow.sender)
        hints: dict[str, list[SenderPasswordHint]] = {}
        async with self._sessionmaker() as session:
            for row in await session.scalars(statement):
                hints.setdefault(row.bank_slug, []).append(
                    SenderPasswordHint(
                        sender=row.sender,
                        sender_name=row.sender_name,
                        rule=row.rule,
                        expected_format=row.expected_format,
                    )
                )
        return hints

    async def locked_senders(self, owner_id: UUID, slug: str) -> set[str]:
        """The senders of this bank's statements that still wait for a password."""
        statement = select(StatementRow.sender).where(
            StatementRow.owner_id == owner_id,
            StatementRow.bank_slug == slug,
            StatementRow.status == StatementStatus.NEEDS_PASSWORD.value,
            StatementRow.sender.is_not(None),
        )
        async with self._sessionmaker() as session:
            return {sender for sender in await session.scalars(statement) if sender}

    async def add_found(self, statements: list[NewStatement]) -> list[UUID]:
        if not statements:
            return []
        rows = [
            {
                "owner_id": new_statement.owner_id,
                "bank_slug": new_statement.bank_slug,
                "source": new_statement.source.value,
                "source_ref": new_statement.source_ref,
                "filename": new_statement.filename,
                "attachment_id": new_statement.attachment_id,
                "received_at": new_statement.received_at,
                "sender": new_statement.sender,
                "status": StatementStatus.FOUND.value,
            }
            for new_statement in statements
        ]
        statement = insert(StatementRow).values(rows)
        statement = statement.on_conflict_do_update(
            index_elements=["owner_id", "source", "source_ref", "filename"],
            set_={
                "attachment_id": statement.excluded.attachment_id,
                "sender": func.coalesce(statement.excluded.sender, StatementRow.sender),
            },
        ).returning(StatementRow.id)
        async with self._sessionmaker() as session:
            statement_ids = list(await session.scalars(statement))
            await session.commit()
            return statement_ids

    async def add_downloaded(
        self, new_statement: NewStatement, sha256: str, pdf_enc: str
    ) -> UUID | None:
        statement = (
            insert(StatementRow)
            .values(
                owner_id=new_statement.owner_id,
                bank_slug=new_statement.bank_slug,
                source=new_statement.source.value,
                source_ref=new_statement.source_ref,
                filename=new_statement.filename,
                attachment_id=new_statement.attachment_id,
                received_at=new_statement.received_at,
                sender=new_statement.sender,
                status=StatementStatus.DOWNLOADED.value,
                sha256=sha256,
                pdf_enc=pdf_enc,
            )
            .on_conflict_do_nothing()
            .returning(StatementRow.id)
        )
        async with self._sessionmaker() as session:
            statement_id = (await session.execute(statement)).scalar_one_or_none()
            await session.commit()
            return statement_id

    async def id_by_sha256(self, owner_id: UUID, sha256: str) -> UUID | None:
        statement = select(StatementRow.id).where(
            StatementRow.owner_id == owner_id, StatementRow.sha256 == sha256
        )
        async with self._sessionmaker() as session:
            return (await session.execute(statement)).scalar_one_or_none()

    async def get(self, owner_id: UUID, statement_id: UUID) -> StoredStatement | None:
        async with self._sessionmaker() as session:
            row = await session.get(StatementRow, statement_id)
            if row is None or row.owner_id != owner_id:
                return None
            return _stored_statement(row)

    async def set_downloaded(self, statement_id: UUID, sha256: str, pdf_enc: str) -> None:
        await self._update_statement(
            statement_id,
            {
                "status": StatementStatus.DOWNLOADED.value,
                "sha256": sha256,
                "pdf_enc": pdf_enc,
                "error": None,
            },
        )

    async def mark(
        self, statement_id: UUID, status: StatementStatus, error: str | None = None
    ) -> None:
        await self._update_statement(statement_id, {"status": status.value, "error": error})

    async def claim_retry(
        self, owner_id: UUID, statement_id: UUID, retryable: list[StatementStatus]
    ) -> bool:
        restart_status = case(
            (StatementRow.pdf_enc.is_(None), StatementStatus.FOUND.value),
            else_=StatementStatus.DOWNLOADED.value,
        )
        statement = (
            update(StatementRow)
            .where(
                StatementRow.id == statement_id,
                StatementRow.owner_id == owner_id,
                StatementRow.status.in_([status.value for status in retryable]),
            )
            .values(status=restart_status, error=None)
            .returning(StatementRow.id)
        )
        async with self._sessionmaker() as session:
            claimed_id = (await session.execute(statement)).scalar_one_or_none()
            await session.commit()
            return claimed_id is not None

    async def save_extraction(
        self,
        owner_id: UUID,
        statement_id: UUID,
        header: StatementHeader,
        transactions: list[NewTransaction],
    ) -> int:
        statement = await self.get(owner_id, statement_id)
        if statement is None:
            return 0
        rows = [
            {
                "owner_id": owner_id,
                "source": TransactionSource.STATEMENT.value,
                "source_ref": str(statement_id),
                "statement_id": statement_id,
                "bank_slug": statement.bank_slug,
                "card_last4": header.card_last4,
                "posted_at": transaction.posted_at,
                "description": transaction.description,
                "amount": transaction.amount,
                "currency": transaction.currency.value,
                "direction": transaction.direction.value,
                "installment": transaction.installment,
                "fingerprint": transaction.fingerprint,
            }
            for transaction in transactions
        ]
        async with self._sessionmaker() as session, session.begin():
            inserted_count = 0
            for chunk in batched(rows, TRANSACTION_INSERT_CHUNK, strict=False):
                inserted = await session.scalars(
                    insert(LedgerTransactionRow)
                    .values(list(chunk))
                    .on_conflict_do_nothing(index_elements=["owner_id", "fingerprint"])
                    .returning(LedgerTransactionRow.id)
                )
                inserted_count += len(list(inserted))
            await session.execute(
                update(StatementRow)
                .where(StatementRow.id == statement_id)
                .values(
                    status=StatementStatus.EXTRACTED.value,
                    error=None,
                    card_last4=header.card_last4,
                    period_start=header.period_start,
                    period_end=header.period_end,
                    due_date=header.due_date,
                    currency=header.currency.value,
                    total_due=header.total_due,
                    minimum_due=header.minimum_due,
                    transaction_count=len(rows),
                )
            )
        return inserted_count

    async def upload_bank_slugs(self, owner_id: UUID) -> set[str]:
        statement = (
            select(StatementRow.bank_slug)
            .where(
                StatementRow.owner_id == owner_id,
                StatementRow.source == StatementSource.UPLOAD.value,
            )
            .distinct()
        )
        async with self._sessionmaker() as session:
            return set(await session.scalars(statement))

    async def ids_in_status(
        self, owner_id: UUID, bank_slug: str, status: StatementStatus
    ) -> list[UUID]:
        statement = (
            select(StatementRow.id)
            .where(
                StatementRow.owner_id == owner_id,
                StatementRow.bank_slug == bank_slug,
                StatementRow.status == status.value,
            )
            .order_by(StatementRow.received_at.desc().nulls_last(), StatementRow.created_at)
        )
        async with self._sessionmaker() as session:
            return list(await session.scalars(statement))

    async def views(
        self, owner_id: UUID, statement_ids: list[UUID] | None = None
    ) -> list[StatementView]:
        statement = select(StatementRow).where(StatementRow.owner_id == owner_id)
        if statement_ids is not None:
            statement = statement.where(StatementRow.id.in_(statement_ids))
        statement = statement.order_by(
            StatementRow.bank_slug, StatementRow.received_at.desc().nulls_last()
        )
        async with self._sessionmaker() as session:
            return [_view(row) for row in await session.scalars(statement)]

    async def transactions_since(self, owner_id: UUID, since: date) -> list[StatementTransaction]:
        statement = (
            select(LedgerTransactionRow)
            .where(
                LedgerTransactionRow.owner_id == owner_id,
                LedgerTransactionRow.source == TransactionSource.STATEMENT.value,
                LedgerTransactionRow.statement_id.is_not(None),
                LedgerTransactionRow.posted_at >= since,
            )
            .order_by(LedgerTransactionRow.posted_at, LedgerTransactionRow.created_at)
        )
        async with self._sessionmaker() as session:
            return [_transaction(row) for row in await session.scalars(statement)]

    async def detail(self, owner_id: UUID, statement_id: UUID) -> StatementRecord | None:
        async with self._sessionmaker() as session:
            row = await session.get(StatementRow, statement_id)
            if row is None or row.owner_id != owner_id:
                return None
            return StatementRecord(
                view=_view(row),
                period_start=row.period_start,
                received_at=row.received_at,
                has_pdf=row.pdf_enc is not None,
            )

    async def search(self, owner_id: UUID, query: TransactionQuery) -> TransactionSearch:
        """Filter in SQL. Totals and top descriptions cover every match, not just the page."""
        conditions = _conditions(owner_id, query)
        rows_statement = (
            select(LedgerTransactionRow)
            .where(*conditions)
            .order_by(LedgerTransactionRow.posted_at.desc(), LedgerTransactionRow.created_at)
            .limit(max(query.limit, 0))
        )
        summary_statement = select(
            func.count(),
            func.min(LedgerTransactionRow.posted_at),
            func.max(LedgerTransactionRow.posted_at),
        ).where(*conditions)
        totals_statement = (
            select(
                LedgerTransactionRow.currency,
                LedgerTransactionRow.direction,
                func.sum(LedgerTransactionRow.amount),
                func.count(),
            )
            .where(*conditions)
            .group_by(LedgerTransactionRow.currency, LedgerTransactionRow.direction)
            .order_by(LedgerTransactionRow.currency, LedgerTransactionRow.direction)
        )
        spend = func.sum(LedgerTransactionRow.amount)
        top_statement = (
            select(
                LedgerTransactionRow.description,
                LedgerTransactionRow.currency,
                spend,
                func.count(),
            )
            .where(
                *conditions,
                LedgerTransactionRow.direction == TransactionDirection.DEBIT.value,
            )
            .group_by(LedgerTransactionRow.description, LedgerTransactionRow.currency)
            .order_by(spend.desc(), LedgerTransactionRow.description)
            .limit(TOP_DESCRIPTIONS)
        )
        sources_statement = (
            select(LedgerTransactionRow.source, func.count())
            .where(*conditions)
            .group_by(LedgerTransactionRow.source)
            .order_by(LedgerTransactionRow.source)
        )
        async with self._sessionmaker() as session:
            rows = list(await session.scalars(rows_statement))
            matched_count, first_date, last_date = (await session.execute(summary_statement)).one()
            totals = (await session.execute(totals_statement)).all()
            top = (await session.execute(top_statement)).all()
            sources = (await session.execute(sources_statement)).all()
        return TransactionSearch(
            transactions=[_ledger(row) for row in rows],
            matched_count=matched_count,
            first_date=first_date,
            last_date=last_date,
            totals=[
                TransactionTotal(
                    currency=Currency(currency),
                    direction=TransactionDirection(direction),
                    amount=amount,
                    count=count,
                )
                for currency, direction, amount, count in totals
            ],
            top_descriptions=[
                DescriptionTotal(
                    description=description, currency=Currency(currency), amount=amount, count=count
                )
                for description, currency, amount, count in top
            ],
            sources=[
                SourceCount(source=TransactionSource(source), count=count)
                for source, count in sources
            ],
        )

    async def record_external(
        self, owner_id: UUID, bank_slug: str, rows: list[ExternalTransaction]
    ) -> int:
        """Store rows from a source other than a statement. A row seen before is skipped."""
        if not rows:
            return 0
        values = [
            {
                "owner_id": owner_id,
                "source": row.source.value,
                "source_ref": row.source_ref,
                "statement_id": None,
                "bank_slug": bank_slug,
                "account_ref": row.account_ref,
                "card_last4": None,
                "posted_at": row.posted_at,
                "description": row.description,
                "amount": row.amount.amount,
                "currency": row.amount.currency.value,
                "direction": row.direction.value,
                "installment": None,
                "category": row.category,
                "fingerprint": external_fingerprint(row),
            }
            for row in rows
        ]
        async with self._sessionmaker() as session, session.begin():
            inserted_count = 0
            for chunk in batched(values, TRANSACTION_INSERT_CHUNK, strict=False):
                inserted = await session.scalars(
                    insert(LedgerTransactionRow)
                    .values(list(chunk))
                    .on_conflict_do_nothing(index_elements=["owner_id", "fingerprint"])
                    .returning(LedgerTransactionRow.id)
                )
                inserted_count += len(list(inserted))
        return inserted_count

    async def fail_unfinished(self) -> int:
        statement = (
            update(StatementRow)
            .where(StatementRow.status.in_([status.value for status in WORKING_STATUSES]))
            .values(status=StatementStatus.FAILED.value, error=RESTART_ERROR)
        )
        async with self._sessionmaker() as session:
            swept = await session.execute(statement)
            await session.commit()
            return swept.rowcount or 0

    async def _update_bank(self, owner_id: UUID, slug: str, values: dict[str, object]) -> None:
        statement = (
            update(BankProfileRow)
            .where(BankProfileRow.owner_id == owner_id, BankProfileRow.slug == slug)
            .values(**values)
        )
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()

    async def _update_statement(self, statement_id: UUID, values: dict[str, object]) -> None:
        statement = update(StatementRow).where(StatementRow.id == statement_id).values(**values)
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()


def _stored_bank(row: BankProfileRow) -> StoredBank:
    return StoredBank(
        owner_id=row.owner_id,
        slug=row.slug,
        display_name=row.display_name,
        password_enc=row.password_enc,
        password_hint=row.password_hint,
        password_format=row.password_format,
    )


def _stored_statement(row: StatementRow) -> StoredStatement:
    return StoredStatement(
        id=row.id,
        owner_id=row.owner_id,
        bank_slug=row.bank_slug,
        source=StatementSource(row.source),
        source_ref=row.source_ref,
        filename=row.filename,
        attachment_id=row.attachment_id,
        status=StatementStatus(row.status),
        pdf_enc=row.pdf_enc,
    )


def _money(amount: Decimal | None, currency: str | None) -> Money | None:
    if amount is None or currency is None:
        return None
    return Money(amount=amount, currency=Currency(currency))


def _view(row: StatementRow) -> StatementView:
    return StatementView(
        id=row.id,
        bank_slug=row.bank_slug,
        status=StatementStatus(row.status),
        source=StatementSource(row.source),
        filename=row.filename,
        period_end=row.period_end,
        due_date=row.due_date,
        total_due=_money(row.total_due, row.currency),
        minimum_due=_money(row.minimum_due, row.currency),
        card_last4=row.card_last4,
        transaction_count=row.transaction_count,
        error=row.error,
    )


def _transaction(row: LedgerTransactionRow) -> StatementTransaction:
    assert row.statement_id is not None
    return StatementTransaction(
        id=row.id,
        statement_id=row.statement_id,
        bank_slug=row.bank_slug,
        card_last4=row.card_last4,
        posted_at=row.posted_at,
        description=row.description,
        amount=Money(amount=row.amount, currency=Currency(row.currency)),
        direction=TransactionDirection(row.direction),
        installment=row.installment,
    )


def external_fingerprint(row: ExternalTransaction) -> str:
    """One row per source reference: a Belo transaction is stored once, however often seen."""
    return hashlib.sha256(f"{row.source.value}:{row.source_ref}".encode()).hexdigest()


def _conditions(owner_id: UUID, query: TransactionQuery) -> list[ColumnElement[bool]]:
    row = LedgerTransactionRow
    conditions: list[ColumnElement[bool]] = [row.owner_id == owner_id]
    if query.since is not None:
        conditions.append(row.posted_at >= query.since)
    if query.until is not None:
        conditions.append(row.posted_at <= query.until)
    if query.text:
        conditions.append(row.description.ilike(f"%{_escape_like(query.text.strip())}%", "\\"))
    if query.source is not None:
        conditions.append(row.source == query.source.value)
    if query.direction is not None:
        conditions.append(row.direction == query.direction.value)
    if query.bank_slug:
        conditions.append(row.bank_slug == query.bank_slug)
    if query.currency is not None:
        conditions.append(row.currency == query.currency.value)
    if query.min_amount is not None:
        conditions.append(row.amount >= query.min_amount)
    if query.max_amount is not None:
        conditions.append(row.amount <= query.max_amount)
    if query.statement_id is not None:
        conditions.append(row.statement_id == query.statement_id)
    return conditions


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _ledger(row: LedgerTransactionRow) -> LedgerTransaction:
    return LedgerTransaction(
        id=row.id,
        source=TransactionSource(row.source),
        source_ref=row.source_ref,
        statement_id=row.statement_id,
        bank_slug=row.bank_slug,
        account_ref=row.account_ref,
        card_last4=row.card_last4,
        posted_at=row.posted_at,
        description=row.description,
        amount=Money(amount=row.amount, currency=Currency(row.currency)),
        direction=TransactionDirection(row.direction),
        installment=row.installment,
        category=row.category,
    )
