from decimal import Decimal
from uuid import UUID, uuid4

from clients.accounts import AccountsClient
from clients.belo_gateway import BeloGatewayClient
from clients.policy import PolicyClient
from contracts.events import DomainEvent, DomainEventType
from contracts.money import Currency, Money
from contracts.payments import PaymentRequest
from contracts.policy import DEFAULT_POLICY
from core.db import Pools
from modules.accounts import AccountsService
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.events import INBOX_EVENT_TYPE, inbox_channel
from modules.payments import PaymentsRepository, PaymentsService
from modules.policy import PolicyRepository, PolicyService
from tests.event_recorder import EventRecorder
from tests.fake_statements import statements_client


def _event(owner_id: UUID, event_type: DomainEventType) -> DomainEvent:
    return DomainEvent(type=event_type, owner_id=owner_id, subject_id=None, summary="test")


async def test_bus_fans_out_to_matching_subscribers_and_the_inbox() -> None:
    recorder = EventRecorder()
    only_policy: list[DomainEvent] = []

    async def keep_policy(event: DomainEvent) -> None:
        only_policy.append(event)

    recorder.client.subscribe(
        "policy-only", keep_policy, frozenset({DomainEventType.POLICY_UPDATED})
    )
    owner_id = uuid4()
    inbox = recorder.realtime.subscribe(inbox_channel(owner_id))
    await recorder.client.publish(_event(owner_id, DomainEventType.RUN_STARTED))
    await recorder.client.publish(_event(owner_id, DomainEventType.POLICY_UPDATED))
    first_live = await anext(inbox)
    await inbox.aclose()
    assert recorder.types() == [DomainEventType.RUN_STARTED, DomainEventType.POLICY_UPDATED]
    assert [event.type for event in only_policy] == [DomainEventType.POLICY_UPDATED]
    assert first_live.type == INBOX_EVENT_TYPE
    assert first_live.payload["type"] == DomainEventType.RUN_STARTED.value


async def test_failing_subscriber_does_not_break_the_publisher() -> None:
    recorder = EventRecorder()

    async def explode(event: DomainEvent) -> None:
        raise RuntimeError("boom")

    recorder.client.subscribe("broken", explode)
    await recorder.client.publish(_event(uuid4(), DomainEventType.RUN_FAILED))
    assert recorder.types() == [DomainEventType.RUN_FAILED]


async def test_payments_publish_operation_events(pools: Pools, owner_id: UUID) -> None:
    recorder = EventRecorder()
    sessionmaker = pools.product.sessionmaker
    gateway = BeloGatewayClient(BeloGatewayService(SimulatedBeloBackend(sessionmaker)))
    payments = PaymentsService(
        PaymentsRepository(sessionmaker),
        PolicyClient(PolicyService(PolicyRepository(sessionmaker), recorder.client)),
        AccountsClient(AccountsService(gateway, statements_client())),
        gateway,
        recorder.realtime,
        recorder.client,
    )
    for amount in ("40", "80", "500"):
        await payments.request_payment(
            PaymentRequest(
                owner_id=owner_id,
                run_id=None,
                account_id="usd-main",
                counterparty="Netflix",
                amount=Money(amount=Decimal(amount), currency=Currency.USD),
                reason="test",
            )
        )
    operation_types = [t for t in recorder.types() if t.value.startswith("operation.")]
    assert operation_types == [
        DomainEventType.OPERATION_PENDING_APPROVAL,
        DomainEventType.OPERATION_PENDING_APPROVAL,
        DomainEventType.OPERATION_BLOCKED,
    ]
    ready = recorder.published[-3]
    assert ready.payload["counterparty"] == "Netflix"
    assert ready.summary.startswith("Solicitud lista para tu aprobación: 40,00 USD a Netflix")


async def test_policy_update_publishes_an_event(pools: Pools) -> None:
    recorder = EventRecorder()
    policy = PolicyService(PolicyRepository(pools.product.sessionmaker), recorder.client)
    owner_id = uuid4()
    await policy.active(owner_id)
    published = await policy.update(owner_id, DEFAULT_POLICY)
    assert recorder.types()[-1] is DomainEventType.POLICY_UPDATED
    assert recorder.published[-1].payload["version"] == published.version
