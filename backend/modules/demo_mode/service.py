from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from clients.accounts import AccountsClient
from clients.advisor import AdvisorClient
from clients.agent import AgentClient
from clients.auth import AuthClient
from clients.belo_connection import BeloConnectionClient
from clients.bill_intake import BillIntakeClient
from clients.calendar import CalendarClient
from clients.events import EventsClient
from clients.gmail import GmailClient
from clients.whatsapp import WhatsAppClient
from contracts.accounts import is_statement_account
from contracts.advisor import ScanTrigger
from contracts.agent import RunPurpose, RunView
from contracts.belo import BeloConnectionState
from contracts.bill_intake import InboundMessage, MessageSource
from contracts.calendar import CalendarItem, CalendarItemStatus, CalendarItemUpdate
from contracts.demo import (
    DemoBill,
    DemoInfo,
    DemoScenarioKind,
    DemoScenarioRequest,
    DemoScenarioResult,
)
from contracts.events import DomainEvent, DomainEventType
from contracts.gmail import GmailConnectionStatus, MailAttachment
from contracts.whatsapp import WhatsAppDocument, WhatsAppLinkStatus, WhatsAppState
from core.background import ExecutionRegistry
from core.logging_config import get_logger
from core.money_format import format_money
from modules.demo_mode.bills import WELCOME_BILLS, demo_bills, expected_result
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
from modules.demo_mode.pdfs import Bill
from modules.demo_mode.persona import DEMO_EMAIL

logger = get_logger(__name__)

INBOX_LINK = "/inbox"
CALENDAR_LINK = "/calendar"
DEFAULT_BILL = WELCOME_BILLS[0]
WELCOME_SUBSCRIBER = "demo_welcome_bills"
SOURCE_NAMES = {MessageSource.GMAIL: "tu Gmail", MessageSource.WHATSAPP: "WhatsApp"}


@dataclass(frozen=True)
class DemoModeDependencies:
    bill_intake: BillIntakeClient
    advisor: AdvisorClient
    gmail: GmailClient
    auth: AuthClient
    belo_connection: BeloConnectionClient
    whatsapp: WhatsAppClient
    calendar: CalendarClient
    accounts: AccountsClient
    agent: AgentClient
    registry: ExecutionRegistry


class DemoModeService:
    """The demo panel's actions. Each one feeds the real pipeline with simulated input."""

    def __init__(self, deps: DemoModeDependencies) -> None:
        self._deps = deps

    def info(self) -> DemoInfo:
        return DemoInfo(
            holder_name="Camila Rojas",
            email=DEMO_EMAIL,
            bills=[
                DemoBill(
                    key=bill.key,
                    company=bill.company,
                    service=bill.service,
                    amount=bill.amount,
                    expected=expected_result(bill.amount),
                )
                for bill in demo_bills(demo_today()).values()
            ],
            whatsapp_ready=True,
        )

    def subscribe(self, events: EventsClient) -> None:
        events.subscribe(
            WELCOME_SUBSCRIBER,
            self.welcome_bills,
            frozenset({DomainEventType.ONBOARDING_COMPLETED}),
        )

    async def welcome_bills(self, event: DomainEvent) -> None:
        """A demo account that ends onboarding gets five bills: paid, held and blocked."""
        if not await self._deps.auth.is_demo(event.owner_id):
            return
        self._deps.registry.spawn(
            uuid4(), self._deliver_welcome_bills(event.owner_id), owner_id=event.owner_id
        )

    async def _deliver_welcome_bills(self, owner_id: UUID) -> None:
        for bill_key in WELCOME_BILLS:
            try:
                await self._bill_by_gmail(owner_id, bill_key)
            except Exception:
                logger.exception("demo_welcome_bill_failed", owner_id=str(owner_id), bill=bill_key)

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
        item = await self._deps.bill_intake.receive_simulated(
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
        return await self._pay(
            owner_id, DemoScenarioKind.BILL_GMAIL, MessageSource.GMAIL, bills[bill_key], item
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
        item = await self._deps.bill_intake.receive_simulated(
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
        return await self._pay(
            owner_id, DemoScenarioKind.BILL_WHATSAPP, MessageSource.WHATSAPP, bill, item
        )

    async def _pay(
        self,
        owner_id: UUID,
        kind: DemoScenarioKind,
        source: MessageSource,
        bill: Bill,
        item: CalendarItem | None,
    ) -> DemoScenarioResult:
        """The agent pays the bill now from the Belo account, and the real rules decide."""
        arrived = f"Llegó por {SOURCE_NAMES[source]} la boleta de {bill.company}."
        if item is None:
            return DemoScenarioResult(
                kind=kind, message=f"{arrived} Kalendium no pudo leerla.", link=INBOX_LINK
            )
        if item.status is not CalendarItemStatus.SCHEDULED:
            return DemoScenarioResult(
                kind=kind,
                message=f"{arrived} Ya estaba en tu calendario, así que no se paga dos veces.",
                link=CALENDAR_LINK,
            )
        run = await self._start_payment_run(owner_id, source, item)
        if run is None:
            return DemoScenarioResult(
                kind=kind,
                message=f"{arrived} Quedó en tu calendario: conecta Belo para pagarla.",
                link=CALENDAR_LINK,
            )
        return DemoScenarioResult(
            kind=kind,
            message=f"{arrived} El agente la está pagando según tus reglas.",
            link=f"{INBOX_LINK}?item={run.id}",
        )

    async def _start_payment_run(
        self, owner_id: UUID, source: MessageSource, item: CalendarItem
    ) -> RunView | None:
        if item.amount is None or item.payee is None:
            return None
        account_id = await self._belo_account(owner_id, item)
        if account_id is None:
            return None
        # The item's own pay run stays off, so the bill is never paid twice.
        await self._deps.calendar.update(owner_id, item.id, CalendarItemUpdate(paused=True))
        due = f", vence el {item.due_date:%d-%m-%Y}" if item.due_date else ""
        instruction = (
            f"Llegó por {SOURCE_NAMES[source]} la boleta de {item.payee} por "
            f"{format_money(item.amount)}{due}. Págala ahora con request_payment, una sola vez: "
            f'desde la cuenta {account_id}, a "{item.payee}", por {item.amount.amount} '
            f'{item.amount.currency.value}, con el motivo "{item.title}". Los datos vienen de '
            "la boleta que leyó Kalendium."
        )
        run = await self._deps.agent.start_task_run(
            owner_id, RunPurpose.CHAT, instruction, item.id, item.title
        )
        logger.info("demo_bill_payment_started", owner_id=str(owner_id), run_id=str(run.id))
        return run

    async def _belo_account(self, owner_id: UUID, item: CalendarItem) -> str | None:
        assert item.amount is not None
        for balance in await self._deps.accounts.balances(owner_id):
            if balance.currency == item.amount.currency and not is_statement_account(
                balance.account_id
            ):
                return balance.account_id
        return None


def demo_phone(owner_id: UUID) -> str:
    """+56 9 0 followed by seven digits from the account id: unique enough, never a real line."""
    return f"+5690{owner_id.int % 10**7:07d}"
