from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from clients.gmail import GmailClient
from clients.whatsapp import WhatsAppClient
from contracts.bill_intake import InboundMessage, MessageSource, MessageStatus
from contracts.gmail import MailAttachment, MailTriggerEvent
from contracts.whatsapp import WhatsAppDocument
from core.background import ExecutionRegistry
from core.logging_config import get_logger
from modules.bill_intake.repository import InboundMessagesRepository

logger = get_logger(__name__)

PROCESSING_FAILED_ERROR = "processing failed"


@dataclass(frozen=True)
class BillIntakeDependencies:
    repository: InboundMessagesRepository
    gmail: GmailClient
    whatsapp: WhatsAppClient
    registry: ExecutionRegistry


class BillIntakeService:
    """Stores each inbound message once and routes it in the background."""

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

    async def process(self, message: InboundMessage) -> None:
        try:
            await self._route(message)
        except Exception:
            logger.exception("bill_intake_failed", message_id=str(message.id))
            await self._repository.mark(
                message.id, MessageStatus.FAILED, error=PROCESSING_FAILED_ERROR
            )

    async def _accept(self, message: InboundMessage) -> None:
        if not await self._repository.insert_once(message):
            logger.info("inbound_message_replayed", source=message.source)
            return
        logger.info("inbound_message_stored", message_id=str(message.id), source=message.source)
        self._deps.registry.spawn(uuid4(), self.process(message), owner_id=message.owner_id)

    async def _route(self, message: InboundMessage) -> None:
        logger.info("inbound_message_waiting", message_id=str(message.id))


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
