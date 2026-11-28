from dataclasses import dataclass
from pathlib import PurePath
from typing import Protocol

from clients.gmail import GmailClient
from clients.whatsapp import WhatsAppClient
from contracts.bill_intake import InboundMessage
from contracts.gmail import MailAttachment
from core.logging_config import get_logger

logger = get_logger(__name__)

PDF_EXTENSION = ".pdf"
PDF_MIME_TYPE = "application/pdf"
PDF_MAGIC = b"%PDF"


class DocumentParser(Protocol):
    """Turns a readable PDF into markdown. The statement pipeline's PDF parser fits."""

    async def markdown(self, pdf: bytes, filename: str) -> str: ...


@dataclass(frozen=True)
class PdfDocument:
    content: bytes
    filename: str


def pdf_attachment(message: InboundMessage) -> MailAttachment | None:
    for attachment in message.attachments:
        is_pdf = (
            PurePath(attachment.filename).suffix.lower() == PDF_EXTENSION
            or attachment.mime_type == PDF_MIME_TYPE
        )
        if is_pdf:
            return attachment
    return None


class MessageDocuments:
    """Downloads the attachments of an inbound message from its own channel."""

    def __init__(
        self, gmail: GmailClient, whatsapp: WhatsAppClient, parser: DocumentParser
    ) -> None:
        self._gmail = gmail
        self._whatsapp = whatsapp
        self._parser = parser

    async def first_pdf(self, message: InboundMessage) -> PdfDocument | None:
        if message.whatsapp_document is not None:
            content = await self._whatsapp.download_document(message.whatsapp_document)
            filename = message.whatsapp_document.filename
        else:
            attachment = pdf_attachment(message)
            if attachment is None:
                return None
            content = await self._gmail.download_attachment(
                message.owner_id, message.external_id, attachment
            )
            filename = attachment.filename
        if not content.startswith(PDF_MAGIC):
            return None
        return PdfDocument(content=content, filename=filename)

    async def attachment_markdown(self, message: InboundMessage) -> str:
        """The first PDF as markdown. Empty when there is none or it cannot be read."""
        pdf = await self.first_pdf(message)
        if pdf is None:
            return ""
        try:
            return await self._parser.markdown(pdf.content, pdf.filename)
        except Exception:
            logger.warning("bill_attachment_unreadable", message_id=str(message.id), exc_info=True)
            return ""
