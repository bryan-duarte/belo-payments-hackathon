from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from clients.advisor import AdvisorClient
from clients.auth import AuthClient
from clients.belo_connection import BeloConnectionClient
from clients.bill_intake import BillIntakeClient
from clients.gmail import GmailClient
from clients.whatsapp import WhatsAppClient
from contracts.advisor import ScanTrigger
from contracts.belo import BeloConnectionState
from contracts.bill_intake import InboundMessage, MessageSource
from contracts.demo import (
    DemoBill,
    DemoInfo,
    DemoScenarioKind,
    DemoScenarioRequest,
    DemoScenarioResult,
)
from contracts.gmail import GmailConnectionStatus, MailAttachment
from contracts.whatsapp import WhatsAppDocument, WhatsAppLinkStatus, WhatsAppState
from core.logging_config import get_logger
from modules.demo_mode.bills import demo_bills
from modules.demo_mode.errors import (
    DemoGmailMissingError,
    DemoModeError,
    DemoWhatsAppMissingError,
    NotADemoAccountError,
)
from modules.demo_mode.mailbox import (
    DEMO_FILE_SCHEME,
    bill_message_id,
    bill_payload,
    demo_today,
)
from modules.demo_mode.persona import BCI_PDF_PASSWORD, DEMO_EMAIL

logger = get_logger(__name__)

INBOX_LINK = "/inbox"
CALENDAR_LINK = "/calendar"
DEFAULT_BILL = "enel"


@dataclass(frozen=True)
class DemoModeDependencies:
    bill_intake: BillIntakeClient
    advisor: AdvisorClient
    gmail: GmailClient
    auth: AuthClient
    belo_connection: BeloConnectionClient
    whatsapp: WhatsAppClient


class DemoModeService:
    """The demo panel's actions. Each one feeds the real pipeline with simulated input."""

    def __init__(self, deps: DemoModeDependencies) -> None:
        self._deps = deps

    def info(self) -> DemoInfo:
        return DemoInfo(
            holder_name="Camila Rojas",
            email=DEMO_EMAIL,
            pdf_password=BCI_PDF_PASSWORD,
            bills=[
                DemoBill(
                    key=bill.key, company=bill.company, service=bill.service, amount=bill.amount
                )
                for bill in demo_bills(demo_today()).values()
            ],
            whatsapp_ready=True,
        )

    async def connect_belo(self, owner_id: UUID, operate: bool) -> BeloConnectionState:
        await self._require_demo(owner_id)
        return await self._deps.belo_connection.connect_demo(owner_id, operate)

    async def connect_whatsapp(self, owner_id: UUID) -> WhatsAppState:
        """Links a fictitious Chilean number, so a judge never types a real phone."""
        await self._require_demo(owner_id)
        return await self._deps.whatsapp.register(owner_id, demo_phone(owner_id))

    async def run(self, owner_id: UUID, request: DemoScenarioRequest) -> DemoScenarioResult:
        await self._require_demo(owner_id)
        match request.kind:
            case DemoScenarioKind.BILL_GMAIL:
                return await self._bill_by_gmail(owner_id, request.bill_key or DEFAULT_BILL)
            case DemoScenarioKind.BILL_WHATSAPP:
                return await self._bill_by_whatsapp(owner_id, request.bill_key or DEFAULT_BILL)
            case DemoScenarioKind.ADVISOR_SCAN:
                result = await self._deps.advisor.scan(owner_id, ScanTrigger.MANUAL)
                return DemoScenarioResult(
                    kind=request.kind,
                    message=(
                        f"Revisamos {result.scanned_transactions} movimientos y abrimos "
                        f"{len(result.created)} sugerencias nuevas."
                    ),
                    link=INBOX_LINK,
                )
        raise DemoModeError(f"scenario {request.kind} is not available yet")

    async def _require_demo(self, owner_id: UUID) -> None:
        if not await self._deps.auth.is_demo(owner_id):
            raise NotADemoAccountError

    async def _bill_by_gmail(self, owner_id: UUID, bill_key: str) -> DemoScenarioResult:
        bills = demo_bills(demo_today())
        if bill_key not in bills:
            raise DemoModeError("unknown demo bill")
        gmail = await self._deps.gmail.status(owner_id)
        if gmail.status is not GmailConnectionStatus.ACTIVE:
            raise DemoGmailMissingError
        payload = bill_payload(bill_message_id(bill_key))
        attachment = payload["attachmentList"][0]
        await self._deps.bill_intake.receive_simulated(
            InboundMessage(
                id=uuid4(),
                owner_id=owner_id,
                source=MessageSource.GMAIL,
                external_id=payload["messageId"],
                sender=payload["sender"],
                subject=payload["subject"],
                body_text=payload["messageText"],
                received_at=datetime.now(UTC),
                attachments=(
                    MailAttachment(
                        attachment_id=attachment["attachmentId"],
                        filename=attachment["filename"],
                        mime_type=attachment["mimeType"],
                    ),
                ),
            )
        )
        logger.info("demo_bill_sent", owner_id=str(owner_id), bill=bill_key, source="gmail")
        return DemoScenarioResult(
            kind=DemoScenarioKind.BILL_GMAIL,
            message=f"Llegó a tu Gmail la boleta de {bills[bill_key].company}. "
            "Kalendium la está leyendo.",
            link=CALENDAR_LINK,
        )

    async def _bill_by_whatsapp(self, owner_id: UUID, bill_key: str) -> DemoScenarioResult:
        bills = demo_bills(demo_today())
        if bill_key not in bills:
            raise DemoModeError("unknown demo bill")
        state = await self._deps.whatsapp.state(owner_id)
        if state.status is not WhatsAppLinkStatus.ACTIVE or state.phone is None:
            raise DemoWhatsAppMissingError
        bill = bills[bill_key]
        message_id = bill_message_id(bill_key)
        received_at = datetime.now(UTC)
        document = WhatsAppDocument(
            message_id=message_id,
            phone_number_id="demo",
            sender_phone=state.phone,
            filename=bill.filename,
            caption=f"Boleta de {bill.company}",
            media_url=f"{DEMO_FILE_SCHEME}{message_id}",
            media_id=None,
            received_at=received_at,
        )
        await self._deps.bill_intake.receive_simulated(
            InboundMessage(
                id=uuid4(),
                owner_id=owner_id,
                source=MessageSource.WHATSAPP,
                external_id=message_id,
                sender=state.phone,
                subject=document.filename,
                body_text=document.caption,
                received_at=received_at,
                attachments=(
                    MailAttachment(attachment_id="", filename=bill.filename, mime_type=None),
                ),
                whatsapp_document=document,
            )
        )
        logger.info("demo_bill_sent", owner_id=str(owner_id), bill=bill_key, source="whatsapp")
        return DemoScenarioResult(
            kind=DemoScenarioKind.BILL_WHATSAPP,
            message=f"Enviaste por WhatsApp la boleta de {bill.company}. "
            "Kalendium la está leyendo.",
            link=CALENDAR_LINK,
        )


def demo_phone(owner_id: UUID) -> str:
    """+56 9 0 followed by seven digits from the account id: unique enough, never a real line."""
    return f"+5690{owner_id.int % 10**7:07d}"
