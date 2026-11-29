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
from contracts.gmail import MailAttachment, MailMessage
from contracts.statements import (
    MAX_UPLOAD_BANKS,
    MAX_UPLOAD_FILES,
    STANDALONE_INGEST_KEY,
    BankProfileView,
    BankRef,
    ExternalTransaction,
    PasswordHint,
    SenderPasswordHint,
    StatementDetail,
    StatementEmail,
    StatementPdf,
    StatementProgress,
    StatementProgressHandler,
    StatementSource,
    StatementStatus,
    StatementTransaction,
    StatementView,
    TransactionQuery,
    TransactionSearch,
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
    UploadBankLimitError,
    UploadFileLimitError,
    WrongPdfPasswordError,
)
from modules.statements.password_hint import password_hint, sender_identity
from modules.statements.pdf_markdown import PdfMarkdownParser
from modules.statements.repository import (
    NewStatement,
    StatementsRepository,
    StoredBank,
    StoredStatement,
)

logger = get_logger(__name__)

SEARCH_PAGE_SIZE = 100
FULL_MESSAGE_CONCURRENCY = 8
HINT_EMAILS_PER_SENDER = 3
DUPLICATE_ERROR = "duplicate"
FLAGGED_ERROR = "la revisión de contenido bloqueó el estado de cuenta"
WRONG_STORED_PASSWORD_ERROR = "la clave guardada no abrió el PDF"
PDF_MAGIC = b"%PDF"
NOT_A_PDF_ERROR = "el archivo no es un PDF"
RETRYABLE_STATUSES = frozenset({StatementStatus.FAILED, StatementStatus.NEEDS_PASSWORD})
FINISHED_STATUSES = frozenset({StatementStatus.EXTRACTED, StatementStatus.FLAGGED})
STATEMENT_ROWS_LIMIT = 1000
PASSWORD_TOKEN_SEPARATOR = " "
MAX_SEARCH_LIMIT = 1000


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
        hints = await self._repository.sender_hints(owner_id)
        return [
            _bank_view(bank, hints.get(bank.slug, []))
            for bank in await self._repository.list_banks(owner_id)
        ]

    async def discover(self, owner_id: UUID, bank_slug: str, months: int) -> list[StatementEmail]:
        bank = await self._known_bank(owner_id, bank_slug)
        since = discovery.window_start(datetime.now(UTC).date(), months)
        found = await asyncio.gather(
            *(
                self._deps.gmail.search(owner_id, query, SEARCH_PAGE_SIZE)
                for query in discovery.gmail_queries(bank, since)
            )
        )
        messages = await self._full_messages(owner_id, discovery.merged(list(found)))
        statement_messages = await discovery.statement_messages(
            self._deps.decisions, bank, messages
        )
        if not statement_messages:
            return []
        hints = await self._sender_hints(statement_messages)
        if hints:
            await self._repository.save_sender_hints(owner_id, bank.slug, list(hints.values()))
            newest = next(hint for hint in hints.values() if hint.rule or hint.expected_format)
            await self._repository.set_hint(
                owner_id, bank.slug, newest.rule, newest.expected_format
            )
        hinted_senders: set[str] = set()
        emails = []
        for message in statement_messages:
            attachment = discovery.statement_pdf(message)
            if attachment is None:
                continue
            sender, _ = sender_identity(message.sender)
            sender_hint = hints.get(sender) if sender not in hinted_senders else None
            hinted_senders.add(sender)
            emails.append(
                StatementEmail(
                    message_id=message.message_id,
                    bank_slug=bank.slug,
                    subject=message.subject,
                    received_at=message.received_at,
                    attachment=attachment,
                    hint=(
                        PasswordHint(
                            rule=sender_hint.rule, expected_format=sender_hint.expected_format
                        )
                        if sender_hint
                        else None
                    ),
                    sender=sender or None,
                )
            )
        return emails

    async def _sender_hints(self, messages: list[MailMessage]) -> dict[str, SenderPasswordHint]:
        """Read each sender's newest emails until one explains the password."""
        by_sender: dict[str, list[MailMessage]] = {}
        names: dict[str, str | None] = {}
        for message in sorted(messages, key=lambda found: found.received_at, reverse=True):
            sender, name = sender_identity(message.sender)
            by_sender.setdefault(sender, []).append(message)
            names.setdefault(sender, name)

        async def first_hint(sender: str) -> SenderPasswordHint | None:
            for message in by_sender[sender][:HINT_EMAILS_PER_SENDER]:
                hint = await password_hint(
                    self._deps.guardrails, self._deps.llm, self._deps.prompts, message.body_text
                )
                if hint is not None:
                    return SenderPasswordHint(
                        sender=sender,
                        sender_name=names[sender],
                        rule=hint.rule,
                        expected_format=hint.expected_format,
                    )
            return None

        found = await asyncio.gather(*(first_hint(sender) for sender in by_sender))
        return {hint.sender: hint for hint in found if hint is not None}

    async def _full_messages(
        self, owner_id: UUID, messages: list[MailMessage]
    ) -> list[MailMessage]:
        limit = asyncio.Semaphore(FULL_MESSAGE_CONCURRENCY)

        async def complete(message: MailMessage) -> MailMessage:
            if not discovery.needs_full_message(message):
                return message
            async with limit:
                try:
                    return await self._deps.gmail.get_message(owner_id, message.message_id)
                except Exception:
                    logger.warning("statement_message_fetch_failed", exc_info=True)
                    return message

        return list(await asyncio.gather(*(complete(message) for message in messages)))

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
                    sender=email.sender,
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
        unlocked_ids = await self.save_password(owner_id, bank_slug, password)
        return await self.ingest(owner_id, unlocked_ids)

    async def save_password(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[UUID]:
        """Add a password that opens a waiting PDF to the saved passwords of the bank.

        A bank can need several: Banco Falabella accounts and CMR cards use different RUT forms.
        Every waiting PDF of the bank goes back to the reader, which tries each saved password.
        """
        bank = await self._bank(owner_id, bank_slug)
        waiting_ids = await self._repository.ids_in_status(
            owner_id, bank_slug, StatementStatus.NEEDS_PASSWORD
        )
        new_password = password.get_secret_value()
        if waiting_ids:
            await self._check_password(owner_id, waiting_ids, new_password)
        saved_passwords = self._saved_passwords(bank)
        if new_password not in saved_passwords:
            saved_passwords = [*saved_passwords, new_password]
            await self._repository.set_password(
                owner_id, bank_slug, self._encode_passwords(saved_passwords)
            )
        logger.info(
            "bank_password_saved",
            owner_id=str(owner_id),
            bank=bank_slug,
            saved_count=len(saved_passwords),
        )
        for statement_id in waiting_ids:
            await self._repository.mark(statement_id, StatementStatus.DOWNLOADED)
        return waiting_ids

    async def check_upload_limits(
        self, owner_id: UUID, bank_names: list[str], file_count: int
    ) -> None:
        if file_count > MAX_UPLOAD_FILES:
            raise UploadFileLimitError
        requested_slugs = {self.bank_slug(name) for name in bank_names}
        uploaded_slugs = await self._repository.upload_bank_slugs(owner_id)
        if len(uploaded_slugs | requested_slugs) > MAX_UPLOAD_BANKS:
            raise UploadBankLimitError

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

    async def store_upload(
        self, owner_id: UUID, bank_slug: str, pdf: bytes, filename: str
    ) -> StatementView:
        """Store an uploaded PDF without reading it. A new PDF comes back as `downloaded`."""
        stored_pdf = await self._store_pdf(
            owner_id, bank_slug, pdf, filename, StatementSource.UPLOAD, None
        )
        return await self._view(owner_id, stored_pdf.statement_id)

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

    async def password_hints(self, owner_id: UUID, bank_slug: str) -> list[SenderPasswordHint]:
        """What the bank's emails say about the password of the PDFs that are still locked.

        Only the senders of locked PDFs, when that is known; otherwise every sender's hint.
        """
        bank = await self._bank(owner_id, bank_slug)
        hints = (await self._repository.sender_hints(owner_id, bank_slug)).get(bank_slug, [])
        if not hints:
            if bank.password_hint is None and bank.password_format is None:
                return []
            return [
                SenderPasswordHint(
                    sender="",
                    sender_name=None,
                    rule=bank.password_hint,
                    expected_format=bank.password_format,
                )
            ]
        locked = await self._repository.locked_senders(owner_id, bank_slug)
        for_locked = [hint for hint in hints if hint.sender in locked]
        return for_locked or hints

    async def list_statements(self, owner_id: UUID) -> list[StatementView]:
        return await self._repository.views(owner_id)

    async def transactions_since(self, owner_id: UUID, since: date) -> list[StatementTransaction]:
        return await self._repository.transactions_since(owner_id, since)

    async def statement_detail(self, owner_id: UUID, statement_id: UUID) -> StatementDetail:
        record = await self._repository.detail(owner_id, statement_id)
        if record is None:
            raise StatementNotFoundError
        bank = await self._repository.get_bank(owner_id, record.view.bank_slug)
        rows = await self._repository.search(
            owner_id, TransactionQuery(statement_id=statement_id, limit=STATEMENT_ROWS_LIMIT)
        )
        return StatementDetail(
            statement=record.view,
            bank_name=bank.display_name if bank is not None else record.view.bank_slug,
            period_start=record.period_start,
            received_at=record.received_at,
            has_pdf=record.has_pdf,
            transactions=rows.transactions,
        )

    async def statement_pdf(self, owner_id: UUID, statement_id: UUID) -> StatementPdf:
        """The PDF to show the user: opened with their saved bank password when it has one."""
        statement = await self._repository.get(owner_id, statement_id)
        if statement is None or statement.pdf_enc is None:
            raise StatementNotFoundError
        bank_pdf = _decode_pdf(self._deps.cipher, statement.pdf_enc)
        if not pdf_crypto.is_encrypted(bank_pdf):
            return StatementPdf(content=bank_pdf, filename=statement.filename, is_locked=False)
        bank = await self._repository.get_bank(owner_id, statement.bank_slug)
        opened = None if bank is None else await self._open_with_saved_passwords(bank, bank_pdf)
        if opened is None:
            return StatementPdf(content=bank_pdf, filename=statement.filename, is_locked=True)
        return StatementPdf(content=opened, filename=statement.filename, is_locked=False)

    async def search_transactions(
        self, owner_id: UUID, query: TransactionQuery
    ) -> TransactionSearch:
        bounded = query.model_copy(update={"limit": min(max(query.limit, 0), MAX_SEARCH_LIMIT)})
        return await self._repository.search(owner_id, bounded)

    async def record_external(
        self, owner_id: UUID, bank_slug: str, rows: list[ExternalTransaction]
    ) -> int:
        inserted_count = await self._repository.record_external(owner_id, bank_slug, rows)
        if inserted_count:
            logger.info(
                "ledger_rows_recorded",
                owner_id=str(owner_id),
                bank=bank_slug,
                inserted=inserted_count,
            )
        return inserted_count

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
        opened = await self._open_with_saved_passwords(bank, bank_pdf)
        if opened is None:
            await self._repository.mark(
                statement.id, StatementStatus.NEEDS_PASSWORD, WRONG_STORED_PASSWORD_ERROR
            )
        return opened

    async def _open_with_saved_passwords(self, bank: StoredBank, bank_pdf: bytes) -> bytes | None:
        for saved_password in self._saved_passwords(bank):
            try:
                return await pdf_crypto.decrypt(bank_pdf, saved_password)
            except WrongPdfPasswordError:
                continue
        return None

    def _saved_passwords(self, bank: StoredBank) -> list[str]:
        """`password_enc` holds one Fernet token per password. Tokens never contain spaces."""
        if bank.password_enc is None:
            return []
        return [
            self._deps.cipher.decrypt(token)
            for token in bank.password_enc.split(PASSWORD_TOKEN_SEPARATOR)
        ]

    def _encode_passwords(self, passwords: list[str]) -> str:
        return PASSWORD_TOKEN_SEPARATOR.join(
            self._deps.cipher.encrypt(password) for password in passwords
        )

    async def _check_password(
        self, owner_id: UUID, statement_ids: list[UUID], password: str
    ) -> None:
        """Raise WrongPdfPasswordError unless the password opens at least one of the PDFs."""
        for statement_id in statement_ids:
            statement = await self._repository.get(owner_id, statement_id)
            if statement is None or statement.pdf_enc is None:
                continue
            try:
                await pdf_crypto.decrypt(
                    _decode_pdf(self._deps.cipher, statement.pdf_enc), password
                )
            except WrongPdfPasswordError:
                continue
            return
        raise WrongPdfPasswordError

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


def _bank_view(bank: StoredBank, hints: list[SenderPasswordHint]) -> BankProfileView:
    return BankProfileView(
        slug=bank.slug,
        display_name=bank.display_name,
        has_password=bank.password_enc is not None,
        password_hint=bank.password_hint,
        password_hints=hints,
    )


def _encode_pdf(cipher: TokenCipher, pdf: bytes) -> str:
    return cipher.encrypt(base64.b64encode(pdf).decode())


def _decode_pdf(cipher: TokenCipher, pdf_enc: str) -> bytes:
    return base64.b64decode(cipher.decrypt(pdf_enc))
