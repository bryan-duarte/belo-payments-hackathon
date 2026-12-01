import asyncio
import io
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from uuid import UUID, uuid4

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from pypdf import PdfReader

from clients.advisor import AdvisorClient
from clients.auth import AuthClient
from clients.belo_connection import BeloConnectionClient
from clients.bill_intake import BillIntakeClient
from clients.gmail import GmailClient
from clients.whatsapp import WhatsAppClient
from contracts.accounts import AccountBalance, statement_account_id
from contracts.agent import RunPurpose, RunStatus, RunView
from contracts.belo import BeloConnectionStatus
from contracts.bill_intake import InboundMessage, MessageSource
from contracts.calendar import (
    CalendarItem,
    CalendarItemKind,
    CalendarItemStatus,
    CalendarItemUpdate,
)
from contracts.demo import DemoBillResult, DemoScenarioKind, DemoScenarioRequest
from contracts.events import DomainEvent, DomainEventType
from contracts.gmail import GmailConnectionStatus
from contracts.money import Currency, Money
from contracts.whatsapp import WhatsAppLinkStatus
from core.background import ExecutionRegistry
from core.config import ComposioSettings, JwtSettings
from core.db import Pools
from modules.auth import AuthService, UsersRepository
from modules.belo_gateway import BeloConnectionsRepository, TokenCipher
from modules.demo_access import DemoAccessService, DemoModeDisabledError
from modules.demo_mode import (
    DemoAwareMailProvider,
    DemoGmailMissingError,
    DemoMailbox,
    DemoModeDependencies,
    DemoModeService,
    DemoWhatsAppMissingError,
    NotADemoAccountError,
)
from modules.demo_mode.bills import WELCOME_BILLS, demo_bills, expected_result
from modules.demo_mode.mailbox import demo_file
from modules.demo_mode.pdfs import statement_pdf
from modules.demo_mode.persona import (
    DEMO_EMAIL,
    SPOTIFY,
    SPOTIFY_NEW,
    SPOTIFY_OLD,
    SUSPICIOUS,
    build_statements,
)
from modules.mail_gateway import GmailConnectionsRepository, GmailService
from modules.statements import banks
from modules.statements.discovery import gmail_queries, merged, window_start
from modules.whatsapp_gateway import WhatsAppGatewayService, WhatsAppPhonesRepository
from scripts.seed_demo_bank import seed_bank_for
from tests.fake_belo_oauth import FakeBeloOAuthServer
from tests.fake_gmail_provider import REDIRECT_URL, FakeGmailProvider
from tests.test_belo_connection import _service as belo_service
from tests.test_whatsapp_activation import FakeKapsoSandbox, _fresh_phone
from tests.test_whatsapp_activation import _service as kapso_service

JWT = JwtSettings(secret=SecretStr("test-secret-that-is-long-enough-for-hs256"))
CONSOLE_URL = "http://localhost:3000"
COMPOSIO = ComposioSettings(gmail_auth_config_id="ac_test")
TODAY = date(2026, 11, 29)


def _auth(pools: Pools) -> AuthClient:
    return AuthClient(AuthService(UsersRepository(pools.product.sessionmaker), JWT))


def _gmail(pools: Pools, auth: AuthClient, real: FakeGmailProvider) -> GmailClient:
    provider = DemoAwareMailProvider(real, DemoMailbox(CONSOLE_URL), auth.is_demo)
    return GmailClient(
        GmailService(
            provider, GmailConnectionsRepository(pools.product.sessionmaker), COMPOSIO, 10_000_000
        )
    )


async def _connected_demo_user(pools: Pools, auth: AuthClient, gmail: GmailClient) -> UUID:
    user = await auth.create_demo_user()
    start = await gmail.start_connect(user.user_id)
    connected_account_id = start.redirect_url.split("connected_account_id=")[1]
    await gmail.confirm(user.user_id, connected_account_id)
    return user.user_id


def test_persona_has_six_months_per_product_and_the_signals_to_find() -> None:
    statements = build_statements(TODAY)
    by_product: dict[str, list] = {}
    for statement in statements:
        by_product.setdefault(statement.product, []).append(statement)
    assert {product: len(items) for product, items in by_product.items()} == {
        "bci_card": 6,
        "cmr_card": 6,
        "falabella_account": 6,
    }
    assert all(statement.period_end <= TODAY for statement in statements)
    bci = by_product["bci_card"]
    last = [line.description for line in bci[-1].lines]
    assert last.count("NETFLIX.COM") == 2
    assert SUSPICIOUS in last
    spotify = [
        next(line.amount for line in statement.lines if line.description == SPOTIFY)
        for statement in bci
    ]
    assert spotify[0] == SPOTIFY_OLD and spotify[-1] == SPOTIFY_NEW
    assert bci[-1].due_date is not None and bci[-1].due_date > TODAY
    assert build_statements(TODAY) == statements


async def test_demo_login_opens_a_fresh_demo_account(pools: Pools) -> None:
    auth = _auth(pools)
    seeder = partial(seed_bank_for, sessionmaker=pools.product.sessionmaker)
    service = DemoAccessService(False, auth, seeder, demo_mode=True)
    assert service.config().demo_mode is True

    first = await auth.user_from_token((await service.enter_demo()).access_token)
    second = await auth.user_from_token((await service.enter_demo()).access_token)

    assert first.is_demo and second.is_demo
    assert first.user_id != second.user_id
    assert await auth.is_demo(first.user_id)


async def test_demo_login_is_refused_when_the_mode_is_off(pools: Pools) -> None:
    auth = _auth(pools)
    service = DemoAccessService(
        False, auth, partial(seed_bank_for, sessionmaker=pools.product.sessionmaker)
    )
    with pytest.raises(DemoModeDisabledError):
        await service.enter_demo()


async def test_demo_gmail_connects_without_composio_and_finds_statements(pools: Pools) -> None:
    auth = _auth(pools)
    real = FakeGmailProvider()
    gmail = _gmail(pools, auth, real)
    user = await auth.create_demo_user()

    start = await gmail.start_connect(user.user_id)
    assert start.redirect_url.startswith(f"{CONSOLE_URL}/demo/gmail?connected_account_id=demo_")
    connected_account_id = start.redirect_url.split("connected_account_id=")[1]
    state = await gmail.confirm(user.user_id, connected_account_id)

    assert state.status is GmailConnectionStatus.ACTIVE
    assert state.email_address == DEMO_EMAIL
    assert real.links == [] and real.triggers == [] and real.executions == []

    since = window_start(date.today(), 12)
    found = {}
    for slug in ("bci", "falabella"):
        bank = banks.by_slug(slug)
        assert bank is not None
        results = [
            await gmail.search(user.user_id, query, 50) for query in gmail_queries(bank, since)
        ]
        found[slug] = merged(results)
    assert len(found["bci"]) == 6
    assert len(found["falabella"]) == 12

    bci_message = found["bci"][0]
    assert "clave" not in bci_message.body_text.lower()
    pdf = await gmail.download_attachment(
        user.user_id, bci_message.message_id, bci_message.attachments[0]
    )
    reader = PdfReader(io.BytesIO(pdf))
    assert not reader.is_encrypted
    assert "ESTADO DE CUENTA" in reader.pages[0].extract_text()


async def test_real_users_still_use_the_real_gmail_provider(pools: Pools) -> None:
    auth = _auth(pools)
    real = FakeGmailProvider()
    gmail = _gmail(pools, auth, real)
    user = await auth.ensure_user_with_password(f"real-{uuid4().hex[:6]}@example.com", "secret")

    start = await gmail.start_connect(user.user_id)

    assert start.redirect_url == REDIRECT_URL
    assert len(real.links) == 1


async def test_demo_belo_connection_never_calls_belo(pools: Pools) -> None:
    belo = FakeBeloOAuthServer()
    repository = BeloConnectionsRepository(
        pools.product.sessionmaker, TokenCipher(SecretStr(Fernet.generate_key().decode()))
    )
    service = belo_service(belo, repository, timedelta(minutes=10))
    owner_id = uuid4()

    state = await service.connect_demo(owner_id, operate=True)
    assert state.status is BeloConnectionStatus.CONNECTED
    assert state.can_operate is True

    await service.disconnect(owner_id)
    assert (await service.status(owner_id)).status is BeloConnectionStatus.DISCONNECTED
    assert belo.token_requests == []


@dataclass
class RecordingBillIntake:
    received: list[InboundMessage] = field(default_factory=list)

    async def receive_simulated(self, message: InboundMessage) -> None:
        self.received.append(message)


@dataclass
class BillOnTheCalendar:
    """Bill intake that puts every bill on the calendar, in the given status."""

    status: CalendarItemStatus = CalendarItemStatus.SCHEDULED
    received: list[InboundMessage] = field(default_factory=list)

    async def receive_simulated(self, message: InboundMessage) -> CalendarItem:
        self.received.append(message)
        now = datetime.now(UTC)
        return CalendarItem(
            id=uuid4(),
            owner_id=message.owner_id,
            kind=CalendarItemKind.BILL,
            title="Pagar Herrera Contadores SpA",
            payee="Herrera Contadores SpA",
            amount=Money(amount=Decimal(120_000), currency=Currency.CLP),
            due_date=TODAY + timedelta(days=10),
            planned_date=TODAY + timedelta(days=8),
            status=self.status,
            subject_key=None,
            next_run_at=None,
            frequency_days=None,
            last_run_id=None,
            last_run_at=None,
            source="bill",
            source_ref=message.external_id,
            fingerprint=message.external_id,
            details={},
            order=None,
            user_edited=False,
            created_at=now,
            updated_at=now,
        )


@dataclass
class RecordingCalendar:
    updates: list[tuple[UUID, CalendarItemUpdate]] = field(default_factory=list)

    async def update(self, owner_id: UUID, item_id: UUID, change: CalendarItemUpdate) -> None:
        self.updates.append((item_id, change))


@dataclass
class BeloAccounts:
    async def balances(self, owner_id: UUID) -> list[AccountBalance]:
        return [
            AccountBalance(
                account_id=statement_account_id("bci", "1234"),
                currency=Currency.CLP,
                available=Decimal(0),
            ),
            AccountBalance(
                account_id="belo-clp-1", currency=Currency.CLP, available=Decimal(1_200_000)
            ),
        ]


@dataclass
class RecordingAgent:
    started: list[tuple[RunPurpose, str, UUID | None, str | None]] = field(default_factory=list)

    async def start_task_run(
        self,
        owner_id: UUID,
        purpose: RunPurpose,
        instruction: str,
        calendar_item_id: UUID | None,
        title: str | None = None,
    ) -> RunView:
        self.started.append((purpose, instruction, calendar_item_id, title))
        return RunView(
            id=uuid4(),
            instruction=instruction,
            status=RunStatus.QUEUED,
            summary=None,
            limit_hit=None,
            operation_id=None,
            created_at=datetime.now(UTC),
            purpose=purpose,
            calendar_item_id=calendar_item_id,
            title=title,
        )


def _demo_service(
    auth: AuthClient,
    gmail: GmailClient,
    intake: RecordingBillIntake | BillOnTheCalendar,
    whatsapp: WhatsAppClient | None = None,
    calendar: RecordingCalendar | None = None,
    agent: RecordingAgent | None = None,
) -> DemoModeService:
    return DemoModeService(
        DemoModeDependencies(
            bill_intake=BillIntakeClient(intake),  # type: ignore[arg-type]
            advisor=AdvisorClient(None),  # type: ignore[arg-type]
            gmail=gmail,
            auth=auth,
            belo_connection=BeloConnectionClient(None),  # type: ignore[arg-type]
            whatsapp=whatsapp or WhatsAppClient(None),  # type: ignore[arg-type]
            calendar=calendar or RecordingCalendar(),  # type: ignore[arg-type]
            accounts=BeloAccounts(),  # type: ignore[arg-type]
            agent=agent or RecordingAgent(),  # type: ignore[arg-type]
            registry=ExecutionRegistry(),
        )
    )


async def test_demo_panel_refuses_real_accounts(pools: Pools) -> None:
    auth = _auth(pools)
    service = _demo_service(auth, _gmail(pools, auth, FakeGmailProvider()), RecordingBillIntake())
    user = await auth.ensure_user_with_password(f"real-{uuid4().hex[:6]}@example.com", "secret")

    with pytest.raises(NotADemoAccountError):
        await service.run(user.user_id, DemoScenarioRequest(kind=DemoScenarioKind.BILL_GMAIL))


async def test_bill_by_gmail_needs_the_demo_gmail(pools: Pools) -> None:
    auth = _auth(pools)
    service = _demo_service(auth, _gmail(pools, auth, FakeGmailProvider()), RecordingBillIntake())
    user = await auth.create_demo_user()

    with pytest.raises(DemoGmailMissingError):
        await service.run(user.user_id, DemoScenarioRequest(kind=DemoScenarioKind.BILL_GMAIL))


async def test_bill_by_gmail_reaches_the_real_intake_with_a_readable_pdf(pools: Pools) -> None:
    auth = _auth(pools)
    gmail = _gmail(pools, auth, FakeGmailProvider())
    intake = RecordingBillIntake()
    service = _demo_service(auth, gmail, intake)
    owner_id = await _connected_demo_user(pools, auth, gmail)

    for _ in range(2):
        result = await service.run(
            owner_id, DemoScenarioRequest(kind=DemoScenarioKind.BILL_GMAIL, bill_key="contadora")
        )
    assert "Herrera Contadores" in result.message

    first, second = intake.received
    assert first.source is MessageSource.GMAIL
    assert first.external_id != second.external_id
    pdf = await gmail.download_attachment(owner_id, first.external_id, first.attachments[0])
    text = PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    assert "Herrera Contadores" in text
    assert "transferencia" in text


def _whatsapp(pools: Pools, auth: AuthClient, kapso: FakeKapsoSandbox) -> WhatsAppClient:
    base = kapso_service(pools, kapso)
    return WhatsAppClient(
        WhatsAppGatewayService(
            WhatsAppPhonesRepository(pools.product.sessionmaker),
            base._settings,
            1_000_000,
            transport=base._transport,
            is_demo_user=auth.is_demo,
            demo_document=demo_file,
        )
    )


async def test_demo_whatsapp_activates_without_kapso_and_receives_a_bill(pools: Pools) -> None:
    auth = _auth(pools)
    kapso = FakeKapsoSandbox()
    whatsapp = _whatsapp(pools, auth, kapso)
    gmail = _gmail(pools, auth, FakeGmailProvider())
    intake = RecordingBillIntake()
    service = _demo_service(auth, gmail, intake, whatsapp)
    owner_id = (await auth.create_demo_user()).user_id

    with pytest.raises(DemoWhatsAppMissingError):
        await service.run(owner_id, DemoScenarioRequest(kind=DemoScenarioKind.BILL_WHATSAPP))

    state = await service.connect_whatsapp(owner_id)
    assert state.status is WhatsAppLinkStatus.ACTIVE
    assert state.phone is not None and state.phone.startswith("+5690")
    assert kapso.created == []

    await service.run(
        owner_id, DemoScenarioRequest(kind=DemoScenarioKind.BILL_WHATSAPP, bill_key="psicologa")
    )
    (message,) = intake.received
    assert message.source is MessageSource.WHATSAPP
    assert message.whatsapp_document is not None
    pdf = await whatsapp.download_document(message.whatsapp_document)
    assert "Centro Psicológico Alma" in PdfReader(io.BytesIO(pdf)).pages[0].extract_text()


async def test_real_whatsapp_users_still_get_a_kapso_code(pools: Pools) -> None:
    auth = _auth(pools)
    kapso = FakeKapsoSandbox()
    whatsapp = _whatsapp(pools, auth, kapso)
    user = await auth.ensure_user_with_password(f"real-{uuid4().hex[:6]}@example.com", "secret")

    state = await whatsapp.register(user.user_id, _fresh_phone())

    assert state.status is WhatsAppLinkStatus.PENDING
    assert len(kapso.created) == 1


def test_no_demo_pdf_ever_asks_for_a_password() -> None:
    for statement in build_statements(TODAY):
        assert not PdfReader(io.BytesIO(statement_pdf(statement))).is_encrypted


def test_demo_bills_cover_each_result_of_the_default_rules() -> None:
    bills = demo_bills(TODAY)
    results = {key: expected_result(bills[key].amount) for key in WELCOME_BILLS}

    assert results == {
        "ingles": DemoBillResult.AUTO_PAID,
        "psicologa": DemoBillResult.AUTO_PAID,
        "contadora": DemoBillResult.NEEDS_APPROVAL,
        "diseno": DemoBillResult.NEEDS_APPROVAL,
        "abogados": DemoBillResult.BLOCKED,
    }
    assert expected_result(Decimal(50_000)) is DemoBillResult.AUTO_PAID
    assert expected_result(Decimal(800_000)) is DemoBillResult.NEEDS_APPROVAL


async def test_a_demo_bill_is_paid_now_through_the_rules_from_the_belo_account(
    pools: Pools,
) -> None:
    auth = _auth(pools)
    gmail = _gmail(pools, auth, FakeGmailProvider())
    calendar, agent = RecordingCalendar(), RecordingAgent()
    service = _demo_service(auth, gmail, BillOnTheCalendar(), calendar=calendar, agent=agent)
    owner_id = await _connected_demo_user(pools, auth, gmail)

    result = await service.run(
        owner_id, DemoScenarioRequest(kind=DemoScenarioKind.BILL_GMAIL, bill_key="contadora")
    )

    ((item_id, change),) = calendar.updates
    assert change.paused is True
    ((purpose, instruction, run_item_id, title),) = agent.started
    assert purpose is RunPurpose.CHAT
    assert run_item_id == item_id
    assert title == "Pagar Herrera Contadores SpA"
    assert "request_payment" in instruction
    assert "belo-clp-1" in instruction
    assert "120000 CLP" in instruction
    assert result.link is not None and result.link.startswith("/inbox?item=")


async def test_a_bill_already_on_the_calendar_is_not_paid_again(pools: Pools) -> None:
    auth = _auth(pools)
    gmail = _gmail(pools, auth, FakeGmailProvider())
    agent = RecordingAgent()
    intake = BillOnTheCalendar(status=CalendarItemStatus.PAID)
    service = _demo_service(auth, gmail, intake, agent=agent)
    owner_id = await _connected_demo_user(pools, auth, gmail)

    result = await service.run(
        owner_id, DemoScenarioRequest(kind=DemoScenarioKind.BILL_GMAIL, bill_key="contadora")
    )

    assert agent.started == []
    assert "no se paga dos veces" in result.message


async def test_a_demo_account_gets_the_welcome_bills_when_onboarding_ends(pools: Pools) -> None:
    auth = _auth(pools)
    gmail = _gmail(pools, auth, FakeGmailProvider())
    intake, agent = BillOnTheCalendar(), RecordingAgent()
    service = _demo_service(auth, gmail, intake, agent=agent)
    owner_id = await _connected_demo_user(pools, auth, gmail)
    real = await auth.ensure_user_with_password(f"real-{uuid4().hex[:6]}@example.com", "secret")

    for user_id in (real.user_id, owner_id):
        await service.welcome_bills(_onboarding_completed(user_id))
    await asyncio.sleep(0.1)

    senders = [message.sender for message in intake.received]
    assert len(senders) == len(WELCOME_BILLS)
    assert "Lucía Morales" in senders[0]
    assert all(message.owner_id == owner_id for message in intake.received)
    assert len(agent.started) == len(WELCOME_BILLS)


def _onboarding_completed(owner_id: UUID) -> DomainEvent:
    return DomainEvent(
        type=DomainEventType.ONBOARDING_COMPLETED,
        owner_id=owner_id,
        subject_id=None,
        summary="Bienvenida completada",
        payload={},
    )
