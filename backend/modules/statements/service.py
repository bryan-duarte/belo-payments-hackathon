import asyncio
import base64
import hashlib
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from pydantic import SecretStr

from clients.decisions import DecisionsClient
from clients.events import EventsClient
from clients.gmail import GmailClient
from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.events import DomainEvent, DomainEventType
from contracts.gmail import MailAttachment
from contracts.statements import (
    STANDALONE_INGEST_KEY,
    BankProfileView,
    BankRef,
    PasswordHint,
    StatementEmail,
    StatementProgress,
    StatementProgressHandler,
    StatementSource,
    StatementStatus,
    StatementTransaction,
    StatementView,
)
from core.background import ExecutionRegistry
from core.crypto import TokenCipher
from core.logging_config import get_logger
from modules.statements import banks, discovery, extraction, pdf_crypto
from modules.statements.banks import KnownBank
from modules.statements.errors import (
    StatementNotFoundError,
    StatementNotRetryableError,
    StatementParseError,
    StatementTooLargeError,
    UnknownBankError,
    WrongPdfPasswordError,
)
from modules.statements.password_hint import password_hint
from modules.statements.pdf_markdown import PdfMarkdownParser
from modules.statements.repository import (
    NewStatement,
    StatementsRepository,
    StoredBank,
    StoredStatement,
)

logger = get_logger(__name__)

SEARCH_MAX_RESULTS = 50
DUPLICATE_ERROR = "duplicate"
FLAGGED_ERROR = "la revisión de contenido bloqueó el estado de cuenta"
WRONG_STORED_PASSWORD_ERROR = "la clave guardada no abrió el PDF"
PDF_MAGIC = b"%PDF"
NOT_A_PDF_ERROR = "el archivo no es un PDF"
RETRYABLE_STATUSES = frozenset({StatementStatus.FAILED, StatementStatus.NEEDS_PASSWORD})
FINISHED_STATUSES = frozenset({StatementStatus.EXTRACTED, StatementStatus.FLAGGED})


@dataclass(frozen=True)
class StatementsDependencies:
    repository: StatementsRepository
    cipher: TokenCipher
    gmail: GmailClient
    decisions: DecisionsClient
    guardrails: GuardrailsClient
    llm: LlmGatewayClient
    prompts: PromptsClient
    events: EventsClient
    parser: PdfMarkdownParser
    registry: ExecutionRegistry
    max_pdf_bytes: int


@dataclass(frozen=True)
class StoredPdf:
    statement_id: UUID
    is_new: bool


class StatementsService:
    """Finds, decrypts, parses and stores bank statements. Never logs passwords or content."""

    def __init__(self, dependencies: StatementsDependencies) -> None:
        self._deps = dependencies
        self._repository = dependencies.repository

    async def ensure_banks(self, owner_id: UUID, names: list[str]) -> list[BankProfileView]:
        """Store the named banks. Return their profiles in the order of the names, once each."""
        resolved_banks = {bank.slug: bank for bank in (banks.resolve(name) for name in names)}
        await self._repository.ensure_banks(
            owner_id,
            [
                BankRef(slug=bank.slug, display_name=bank.display_name)
                for bank in resolved_banks.values()
            ],
        )
        stored_banks = {bank.slug: bank for bank in await self.banks(owner_id)}
        return [stored_banks[slug] for slug in resolved_banks]

    def bank_slug(self, bank_name: str) -> str:
        return banks.resolve(bank_name).slug

    async def banks(self, owner_id: UUID) -> list[BankProfileView]:
        return [_bank_view(bank) for bank in await self._repository.list_banks(owner_id)]

    async def discover(self, owner_id: UUID, bank_slug: str, months: int) -> list[StatementEmail]:
        bank = await self._known_bank(owner_id, bank_slug)
        messages = await self._deps.gmail.search(
            owner_id, discovery.gmail_query(bank, months), SEARCH_MAX_RESULTS
        )
        statement_messages = await discovery.statement_messages(
            self._deps.decisions, bank, messages
        )
        if not statement_messages:
            return []
        newest_hint = await password_hint(
            self._deps.guardrails,
            self._deps.llm,
            self._deps.prompts,
            statement_messages[0].body_text,
        )
        if newest_hint is not None:
            await self._repository.set_hint(
                owner_id, bank.slug, newest_hint.rule, newest_hint.expected_format
            )
        return [
            StatementEmail(
                message_id=message.message_id,
                bank_slug=bank.slug,
                subject=message.subject,
                received_at=message.received_at,
                attachment=attachment,
                hint=newest_hint if index == 0 else None,
            )
            for index, message in enumerate(statement_messages)
            if (attachment := discovery.statement_pdf(message)) is not None
        ]

    async def register(self, owner_id: UUID, emails: list[StatementEmail]) -> list[StatementView]:
        unique_emails = {
            (email.message_id, email.attachment.filename): email for email in emails
        }.values()
        statement_ids = await self._repository.add_found(
            [
                NewStatement(
                    owner_id=owner_id,
                    bank_slug=email.bank_slug,
                    source=StatementSource.GMAIL,
                    source_ref=email.message_id,
                    filename=email.attachment.filename,
                    attachment_id=email.attachment.attachment_id,
                    received_at=email.received_at,
                )
                for email in unique_emails
            ]
        )
        return await self._repository.views(owner_id, statement_ids)

    async def ingest(
        self,
        owner_id: UUID,
        statement_ids: list[UUID],
        on_progress: StatementProgressHandler | None = None,
    ) -> list[StatementView]:
        await asyncio.gather(
            *(
                self._ingest_one(owner_id, statement_id, on_progress)
                for statement_id in statement_ids
            )
        )
        return await self._repository.views(owner_id, statement_ids)

    async def submit_password(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[StatementView]:
        await self._bank(owner_id, bank_slug)
        waiting_ids = await self._repository.ids_in_status(
            owner_id, bank_slug, StatementStatus.NEEDS_PASSWORD
        )
        if waiting_ids:
            await self._check_password(owner_id, waiting_ids[0], password.get_secret_value())
        await self._repository.set_password(
            owner_id, bank_slug, self._deps.cipher.encrypt(password.get_secret_value())
        )
        logger.info("bank_password_saved", owner_id=str(owner_id), bank=bank_slug)
        for statement_id in waiting_ids:
            await self._repository.mark(statement_id, StatementStatus.DOWNLOADED)
        return await self.ingest(owner_id, waiting_ids)

    async def try_password(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[StatementView] | None:
        """Like `submit_password`, but a wrong password returns None instead of raising."""
        try:
            return await self.submit_password(owner_id, bank_slug, password)
        except WrongPdfPasswordError:
            return None

    async def ingest_bytes(
        self,
        owner_id: UUID,
        bank_slug: str,
        pdf: bytes,
        filename: str,
        source: StatementSource,
        source_ref: str | None = None,
    ) -> StatementView:
        stored_pdf = await self._store_pdf(owner_id, bank_slug, pdf, filename, source, source_ref)
        if not stored_pdf.is_new:
            return await self._view(owner_id, stored_pdf.statement_id)
        [view] = await self.ingest(owner_id, [stored_pdf.statement_id])
        return view

    async def upload(
        self, owner_id: UUID, bank_slug: str, pdf: bytes, filename: str
    ) -> StatementView:
        stored_pdf = await self._store_pdf(
            owner_id, bank_slug, pdf, filename, StatementSource.UPLOAD, None
        )
        if not stored_pdf.is_new:
            return await self._view(owner_id, stored_pdf.statement_id)
        return await self._start_ingest(owner_id, stored_pdf.statement_id)

    async def retry(self, owner_id: UUID, statement_id: UUID) -> StatementView:
        if await self._repository.get(owner_id, statement_id) is None:
            raise StatementNotFoundError
        is_claimed = await self._repository.claim_retry(
            owner_id, statement_id, list(RETRYABLE_STATUSES)
        )
        if not is_claimed:
            raise StatementNotRetryableError
        return await self._start_ingest(owner_id, statement_id)

    async def delete_password(self, owner_id: UUID, bank_slug: str) -> None:
        await self._bank(owner_id, bank_slug)
        await self._repository.set_password(owner_id, bank_slug, None)
        logger.info("bank_password_deleted", owner_id=str(owner_id), bank=bank_slug)

    async def sweep_unfinished(self) -> int:
        swept_count = await self._repository.fail_unfinished()
        logger.info("statements_swept", count=swept_count)
        return swept_count

    async def hint_for(self, owner_id: UUID, bank_slug: str) -> PasswordHint:
        bank = await self._bank(owner_id, bank_slug)
        return PasswordHint(rule=bank.password_hint, expected_format=bank.password_format)

    async def list_statements(self, owner_id: UUID) -> list[StatementView]:
        return await self._repository.views(owner_id)

    async def transactions_since(self, owner_id: UUID, since: date) -> list[StatementTransaction]:
        return await self._repository.transactions_since(owner_id, since)

    async def _store_pdf(
        self,
        owner_id: UUID,
        bank_slug: str,
        pdf: bytes,
        filename: str,
        source: StatementSource,
        source_ref: str | None,
    ) -> StoredPdf:
        await self._bank(owner_id, bank_slug)
        if len(pdf) > self._deps.max_pdf_bytes:
            raise StatementTooLargeError
        if not pdf.startswith(PDF_MAGIC):
            raise StatementParseError(NOT_A_PDF_ERROR)
        sha256 = hashlib.sha256(pdf).hexdigest()
        new_statement = NewStatement(
            owner_id=owner_id,
            bank_slug=bank_slug,
            source=source,
            source_ref=source_ref or sha256,
            filename=filename,
            attachment_id=None,
            received_at=datetime.now(UTC),
        )
        statement_id = await self._repository.add_downloaded(
            new_statement, sha256, _encode_pdf(self._deps.cipher, pdf)
        )
        if statement_id is not None:
            return StoredPdf(statement_id=statement_id, is_new=True)
        existing_id = await self._repository.id_by_sha256(owner_id, sha256)
        if existing_id is None:
            raise StatementNotFoundError
        return StoredPdf(statement_id=existing_id, is_new=False)

    async def _start_ingest(self, owner_id: UUID, statement_id: UUID) -> StatementView:
        self._deps.registry.spawn(
            uuid4(),
            self._ingest_one(owner_id, statement_id, None, is_standalone=True),
            owner_id=owner_id,
        )
        return await self._view(owner_id, statement_id)

    async def _view(self, owner_id: UUID, statement_id: UUID) -> StatementView:
        [view] = await self._repository.views(owner_id, [statement_id])
        return view

    async def _ingest_one(
        self,
        owner_id: UUID,
        statement_id: UUID,
        on_progress: StatementProgressHandler | None,
        is_standalone: bool = False,
    ) -> None:
        statement = await self._repository.get(owner_id, statement_id)
        if statement is None:
            return
        final_status = await self._advance_safely(statement, is_standalone)
        if on_progress is not None:
            await on_progress(
                StatementProgress(
                    statement_id=statement_id, bank_slug=statement.bank_slug, status=final_status
                )
            )

    async def _advance_safely(
        self, statement: StoredStatement, is_standalone: bool
    ) -> StatementStatus:
        if statement.status in FINISHED_STATUSES:
            return statement.status
        try:
            return await self._advance(statement, is_standalone)
        except Exception as error:
            logger.exception(
                "statement_ingest_failed",
                statement_id=str(statement.id),
                error=type(error).__name__,
            )
            reason = (
                error.reason if isinstance(error, StatementParseError) else type(error).__name__
            )
            await self._repository.mark(statement.id, StatementStatus.FAILED, reason)
            return StatementStatus.FAILED

    async def _advance(self, statement: StoredStatement, is_standalone: bool) -> StatementStatus:
        bank_pdf = await self._bank_pdf(statement)
        if bank_pdf is None:
            await self._repository.mark(statement.id, StatementStatus.FAILED, DUPLICATE_ERROR)
            return StatementStatus.FAILED
        readable_pdf = await self._readable_pdf(statement, bank_pdf)
        if readable_pdf is None:
            return StatementStatus.NEEDS_PASSWORD
        markdown = await self._deps.parser.markdown(readable_pdf, statement.filename)
        await self._repository.mark(statement.id, StatementStatus.PARSED)
        verdict = await self._deps.guardrails.check_content(markdown)
        if not verdict.allowed:
            await self._flag(statement, [violation.code for violation in verdict.violations])
            return StatementStatus.FLAGGED
        extracted = await extraction.extract_statement(self._deps.llm, self._deps.prompts, markdown)
        inserted_count = await self._repository.save_extraction(
            statement.owner_id,
            statement.id,
            extraction.statement_header(extracted),
            extraction.statement_transactions(statement.owner_id, statement.bank_slug, extracted),
        )
        await self._publish_ingested(statement, len(extracted.rows), inserted_count, is_standalone)
        return StatementStatus.EXTRACTED

    async def _bank_pdf(self, statement: StoredStatement) -> bytes | None:
        if statement.pdf_enc is not None:
            return _decode_pdf(self._deps.cipher, statement.pdf_enc)
        pdf = await self._deps.gmail.download_attachment(
            statement.owner_id,
            statement.source_ref,
            MailAttachment(
                attachment_id=statement.attachment_id or "",
                filename=statement.filename,
                mime_type=None,
            ),
        )
        sha256 = hashlib.sha256(pdf).hexdigest()
        existing_id = await self._repository.id_by_sha256(statement.owner_id, sha256)
        if existing_id is not None and existing_id != statement.id:
            return None
        await self._repository.set_downloaded(
            statement.id, sha256, _encode_pdf(self._deps.cipher, pdf)
        )
        return pdf

    async def _readable_pdf(self, statement: StoredStatement, bank_pdf: bytes) -> bytes | None:
        if not pdf_crypto.is_encrypted(bank_pdf):
            return bank_pdf
        bank = await self._repository.get_bank(statement.owner_id, statement.bank_slug)
        if bank is None or bank.password_enc is None:
            await self._repository.mark(statement.id, StatementStatus.NEEDS_PASSWORD)
            return None
        try:
            return await pdf_crypto.decrypt(bank_pdf, self._deps.cipher.decrypt(bank.password_enc))
        except WrongPdfPasswordError:
            await self._repository.mark(
                statement.id, StatementStatus.NEEDS_PASSWORD, WRONG_STORED_PASSWORD_ERROR
            )
            return None

    async def _check_password(self, owner_id: UUID, statement_id: UUID, password: str) -> None:
        statement = await self._repository.get(owner_id, statement_id)
        if statement is None or statement.pdf_enc is None:
            raise StatementNotFoundError
        await pdf_crypto.decrypt(_decode_pdf(self._deps.cipher, statement.pdf_enc), password)

    async def _flag(self, statement: StoredStatement, codes: list[str]) -> None:
        await self._repository.mark(statement.id, StatementStatus.FLAGGED, FLAGGED_ERROR)
        logger.warning("statement_flagged", statement_id=str(statement.id), codes=codes)
        await self._deps.events.publish(
            DomainEvent(
                type=DomainEventType.MESSAGE_FLAGGED,
                owner_id=statement.owner_id,
                subject_id=statement.id,
                summary=f"Se retuvo para revisión un estado de cuenta de {statement.bank_slug}",
                payload={"source": "statement", "codes": codes},
            )
        )

    async def _publish_ingested(
        self,
        statement: StoredStatement,
        row_count: int,
        inserted_count: int,
        is_standalone: bool,
    ) -> None:
        logger.info(
            "statement_extracted",
            statement_id=str(statement.id),
            rows=row_count,
            inserted=inserted_count,
        )
        await self._deps.events.publish(
            DomainEvent(
                type=DomainEventType.STATEMENT_INGESTED,
                owner_id=statement.owner_id,
                subject_id=statement.id,
                summary=(
                    f"Se leyeron {row_count} movimientos de un estado de cuenta de "
                    f"{statement.bank_slug}"
                ),
                payload={
                    "statement_id": str(statement.id),
                    "bank_slug": statement.bank_slug,
                    "row_count": row_count,
                    "inserted_count": inserted_count,
                    STANDALONE_INGEST_KEY: is_standalone,
                },
            )
        )

    async def _bank(self, owner_id: UUID, bank_slug: str) -> StoredBank:
        bank = await self._repository.get_bank(owner_id, bank_slug)
        if bank is None:
            raise UnknownBankError(bank_slug)
        return bank

    async def _known_bank(self, owner_id: UUID, bank_slug: str) -> KnownBank:
        stored_bank = await self._bank(owner_id, bank_slug)
        return banks.by_slug(bank_slug) or banks.resolve(stored_bank.display_name)


def _bank_view(bank: StoredBank) -> BankProfileView:
    return BankProfileView(
        slug=bank.slug,
        display_name=bank.display_name,
        has_password=bank.password_enc is not None,
        password_hint=bank.password_hint,
    )


def _encode_pdf(cipher: TokenCipher, pdf: bytes) -> str:
    return cipher.encrypt(base64.b64encode(pdf).decode())


def _decode_pdf(cipher: TokenCipher, pdf_enc: str) -> bytes:
    return base64.b64decode(cipher.decrypt(pdf_enc))
