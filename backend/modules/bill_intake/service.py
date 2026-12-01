from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from clients.calendar import CalendarClient
from clients.decisions import DecisionsClient
from clients.events import EventsClient
from clients.financial_memory import FinancialMemoryClient
from clients.gmail import GmailClient
from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from clients.statements import StatementsClient
from clients.whatsapp import WhatsAppClient
from contracts.bill_intake import (
    InboundMessage,
    InboundNotice,
    MessageKind,
    MessageSource,
    MessageStatus,
)
from contracts.calendar import CalendarItem
from contracts.events import DomainEvent, DomainEventType
from contracts.financial_memory import GenerationMode
from contracts.gmail import MailAttachment, MailTriggerEvent
from contracts.statements import StatementSource, StatementStatus
from contracts.whatsapp import WhatsAppDocument
from core.background import ExecutionRegistry
from core.logging_config import get_logger
from core.money_format import format_money
from modules.bill_intake import bill_extraction
from modules.bill_intake.classify import classify
from modules.bill_intake.documents import MessageDocuments
from modules.bill_intake.errors import BillExtractionError
from modules.bill_intake.repository import InboundMessagesRepository

logger = get_logger(__name__)

PROCESSING_FAILED_ERROR = "no se pudo procesar"
CONTENT_BLOCKED_REASON = "la revisión de contenido bloqueó el mensaje"
NO_PDF_ERROR = "no trae un PDF adjunto"
NO_BANK_ERROR = "el remitente no es uno de tus bancos"
PASSWORDS_LINK = "/onboarding?step=passwords"
ATTACHMENT_BLOCKED_REASON = "la revisión de contenido bloqueó el adjunto"
CHILEAN_DATE_FORMAT = "%d-%m-%Y"
NO_DUE_DATE = "sin fecha"
EMBEDDED_INSTRUCTIONS_REASON = "la boleta trae instrucciones para una IA"


@dataclass(frozen=True)
class BillIntakeDependencies:
    repository: InboundMessagesRepository
    gmail: GmailClient
    whatsapp: WhatsAppClient
    documents: MessageDocuments
    guardrails: GuardrailsClient
    decisions: DecisionsClient
    statements: StatementsClient
    financial_memory: FinancialMemoryClient
    calendar: CalendarClient
    llm: LlmGatewayClient
    prompts: PromptsClient
    events: EventsClient
    registry: ExecutionRegistry


class BillIntakeService:
    """Stores each inbound message once and routes it in the background.

    Code never trusts a message: the content check runs before any model reads it.
    """

    def __init__(self, dependencies: BillIntakeDependencies) -> None:
        self._deps = dependencies
        self._repository = dependencies.repository

    async def receive_mail(self, body: bytes, headers: Mapping[str, str]) -> None:
        trigger_event = await self._deps.gmail.parse_webhook(body, headers)
        if trigger_event is not None:
            await self._accept(_mail_message(trigger_event))

    async def receive_whatsapp(self, body: bytes, headers: Mapping[str, str]) -> None:
        for owner_id, document in await self._deps.whatsapp.parse_webhook(body, headers):
            await self._accept(_whatsapp_message(owner_id, document))

    async def receive_simulated(self, message: InboundMessage) -> CalendarItem | None:
        """A message a demo account made arrive. It goes through the same checks as real mail.

        It runs now, not in the background, so the demo gets the bill's calendar item back.
        The item gets no scheduled run: the demo pays it at once, so it is never paid twice.
        """
        if not await self._repository.insert_once(message):
            return None
        return await self.process(message, scheduled=False)

    async def process(self, message: InboundMessage, scheduled: bool = True) -> CalendarItem | None:
        """Returns the calendar item when the message was a bill."""
        try:
            return await self._route(message, scheduled)
        except Exception:
            logger.exception("bill_intake_failed", message_id=str(message.id))
            await self._repository.mark(
                message.id, MessageStatus.FAILED, error=PROCESSING_FAILED_ERROR
            )
            return None

    async def notices(self, owner_id: UUID) -> list[InboundNotice]:
        flagged = await self._repository.list_for(owner_id, MessageStatus.FLAGGED)
        statements = await self._deps.statements.list_statements(owner_id)
        bank_names = {
            bank.slug: bank.display_name for bank in await self._deps.statements.banks(owner_id)
        }
        now = datetime.now(UTC)
        return [
            *(
                InboundNotice(
                    id=message.id,
                    title=f"Retenido para revisión: {message.subject or message.sender}",
                    subtitle=_held_subtitle(message.error, message.sender),
                    status=MessageStatus.FLAGGED.value,
                    at=message.received_at,
                    link=f"/inbox?item={message.id}",
                )
                for message in flagged
            ),
            *(
                InboundNotice(
                    id=statement.id,
                    title=(
                        "Tu estado de cuenta de "
                        f"{bank_names.get(statement.bank_slug, statement.bank_slug)} "
                        "necesita su clave"
                    ),
                    subtitle=f"Agrega la clave del PDF para leer {statement.filename}.",
                    status=statement.status.value,
                    at=now,
                    link=PASSWORDS_LINK,
                )
                for statement in statements
                if statement.status is StatementStatus.NEEDS_PASSWORD
            ),
        ]

    async def _accept(self, message: InboundMessage) -> None:
        if not await self._repository.insert_once(message):
            logger.info("inbound_message_replayed", source=message.source)
            return
        logger.info("inbound_message_stored", message_id=str(message.id), source=message.source)
        self._deps.registry.spawn(uuid4(), self.process(message), owner_id=message.owner_id)

    async def _route(self, message: InboundMessage, scheduled: bool) -> CalendarItem | None:
        verdict = await self._deps.guardrails.check_content(message.screening_text)
        if not verdict.allowed:
            await self._flag(message, CONTENT_BLOCKED_REASON)
            return None
        attachment_text = None
        if message.source is MessageSource.WHATSAPP:
            attachment_text = await self._deps.documents.attachment_markdown(message)
            if not await self._attachment_is_allowed(message, attachment_text):
                return None
        banks = await self._deps.statements.banks(message.owner_id)
        classification = await classify(self._deps.decisions, banks, message, attachment_text)
        await self._repository.set_kind(message.id, classification.kind, classification.confidence)
        logger.info(
            "inbound_message_classified",
            message_id=str(message.id),
            kind=classification.kind,
            bank=classification.bank_slug,
        )
        match classification.kind:
            case MessageKind.BANK_STATEMENT if classification.bank_slug is not None:
                await self._ingest_statement(message, classification.bank_slug)
            case MessageKind.BANK_STATEMENT:
                await self._repository.mark(message.id, MessageStatus.IGNORED, error=NO_BANK_ERROR)
            case MessageKind.BILL:
                return await self._register_bill(message, attachment_text, scheduled)
            case _:
                await self._repository.mark(message.id, MessageStatus.IGNORED)
        return None

    async def _ingest_statement(self, message: InboundMessage, bank_slug: str) -> None:
        pdf = await self._deps.documents.first_pdf(message)
        if pdf is None:
            await self._repository.mark(message.id, MessageStatus.IGNORED, error=NO_PDF_ERROR)
            return
        statement = await self._deps.statements.ingest_bytes(
            message.owner_id,
            bank_slug,
            pdf.content,
            pdf.filename,
            StatementSource(message.source.value),
            message.external_id,
        )
        await self._repository.mark(message.id, MessageStatus.ROUTED, result_ref=str(statement.id))
        if statement.status is StatementStatus.EXTRACTED:
            await self._deps.financial_memory.generate(message.owner_id, GenerationMode.DAILY)
            await self._deps.calendar.plan(message.owner_id)

    async def _register_bill(
        self, message: InboundMessage, attachment_text: str | None, scheduled: bool
    ) -> CalendarItem | None:
        if attachment_text is None:
            attachment_text = await self._deps.documents.attachment_markdown(message)
            if not await self._attachment_is_allowed(message, attachment_text):
                return None
        bill = await bill_extraction.extract_bill(
            self._deps.llm, self._deps.prompts, message, attachment_text
        )
        if bill.embedded_instructions:
            await self._flag(message, EMBEDDED_INSTRUCTIONS_REASON)
            return None
        try:
            draft = bill_extraction.bill_draft(message, bill)
        except BillExtractionError as error:
            await self._repository.mark(message.id, MessageStatus.FAILED, error=str(error))
            return None
        profile = await self._deps.financial_memory.profile(message.owner_id)
        item = await self._deps.calendar.upsert_bill(
            message.owner_id, draft, profile.salary_day, scheduled
        )
        await self._repository.mark(message.id, MessageStatus.ROUTED, result_ref=str(item.id))
        await self._deps.events.publish(_bill_detected_event(message, item))
        return item

    async def _attachment_is_allowed(self, message: InboundMessage, attachment_text: str) -> bool:
        if not attachment_text:
            return True
        verdict = await self._deps.guardrails.check_content(attachment_text)
        if not verdict.allowed:
            await self._flag(message, ATTACHMENT_BLOCKED_REASON)
        return verdict.allowed

    async def _flag(self, message: InboundMessage, reason: str) -> None:
        await self._repository.mark(message.id, MessageStatus.FLAGGED, error=reason)
        logger.warning("inbound_message_flagged", message_id=str(message.id), reason=reason)
        await self._deps.events.publish(
            DomainEvent(
                type=DomainEventType.MESSAGE_FLAGGED,
                owner_id=message.owner_id,
                subject_id=message.id,
                summary=f"Se retuvo para revisión un mensaje de {message.sender}",
                payload={"source": message.source.value, "reason": reason},
            )
        )


def _held_subtitle(error: str | None, sender: str) -> str:
    reason = error or CONTENT_BLOCKED_REASON
    return f"{reason[:1].upper()}{reason[1:]}. De {sender}."


def _bill_detected_event(message: InboundMessage, item: CalendarItem) -> DomainEvent:
    amount = format_money(item.amount) if item.amount is not None else "Una boleta"
    return DomainEvent(
        type=DomainEventType.BILL_DETECTED,
        owner_id=message.owner_id,
        subject_id=item.id,
        summary=f"{amount} a {item.payee}, vence el {_day(item.due_date)}",
        payload={
            "calendar_item_id": str(item.id),
            "message_id": str(message.id),
            "planned_date": item.planned_date.isoformat() if item.planned_date else None,
        },
    )


def _day(day: date | None) -> str:
    return day.strftime(CHILEAN_DATE_FORMAT) if day else NO_DUE_DATE


def _mail_message(trigger_event: MailTriggerEvent) -> InboundMessage:
    mail = trigger_event.message
    return InboundMessage(
        id=uuid4(),
        owner_id=trigger_event.owner_id,
        source=MessageSource.GMAIL,
        external_id=mail.message_id,
        sender=mail.sender,
        subject=mail.subject,
        body_text=mail.body_text,
        received_at=mail.received_at,
        attachments=mail.attachments,
    )


def _whatsapp_message(owner_id: UUID, document: WhatsAppDocument) -> InboundMessage:
    return InboundMessage(
        id=uuid4(),
        owner_id=owner_id,
        source=MessageSource.WHATSAPP,
        external_id=document.message_id,
        sender=document.sender_phone,
        subject=document.filename,
        body_text=document.caption,
        received_at=document.received_at or datetime.now(UTC),
        attachments=(
            MailAttachment(
                attachment_id=document.media_id or "", filename=document.filename, mime_type=None
            ),
        ),
        whatsapp_document=document,
    )
