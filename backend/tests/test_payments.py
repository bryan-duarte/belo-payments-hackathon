import asyncio
from decimal import Decimal
from uuid import UUID

import pytest

from clients.accounts import AccountsClient
from clients.belo_gateway import BeloGatewayClient
from clients.policy import PolicyClient
from clients.realtime import RealtimeClient
from contracts.belo import TransferOrder
from contracts.memory import DecisionMemoryInput
from contracts.money import Currency, Money
from contracts.payments import DecisionActor, OperationStatus, PaymentRequest
from contracts.policy import DEFAULT_POLICY, RiskSettings, RuleEffect, Verdict
from core.db import Pools
from modules.accounts import AccountsService
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.payments import OperationStateError, PaymentsRepository, PaymentsService
from modules.policy import PolicyRepository, PolicyService
from modules.realtime import InMemorySseBackend, RealtimeService
from tests.event_recorder import EventRecorder
from tests.fake_statements import statements_client

USD_ACCOUNT = "usd-main"


@pytest.fixture
def gateway(pools: Pools) -> BeloGatewayClient:
    return BeloGatewayClient(BeloGatewayService(SimulatedBeloBackend(pools.product.sessionmaker)))


@pytest.fixture
def payments(pools: Pools, gateway: BeloGatewayClient) -> PaymentsService:
    return PaymentsService(
        PaymentsRepository(pools.product.sessionmaker),
        PolicyClient(
            PolicyService(PolicyRepository(pools.product.sessionmaker), EventRecorder().client)
        ),
        AccountsClient(AccountsService(gateway, statements_client())),
        gateway,
        RealtimeClient(RealtimeService(InMemorySseBackend())),
        EventRecorder().client,
    )


def _request(owner_id: UUID, amount: str) -> PaymentRequest:
    return PaymentRequest(
        owner_id=owner_id,
        run_id=None,
        account_id=USD_ACCOUNT,
        counterparty="Netflix",
        amount=Money(amount=Decimal(amount), currency=Currency.USD),
        reason="Monthly streaming",
    )


async def _usd_available(gateway: BeloGatewayClient, owner_id: UUID) -> Decimal:
    return (await gateway.get_account(owner_id, USD_ACCOUNT)).available


async def test_the_agent_never_moves_money_without_the_user(
    payments: PaymentsService, gateway: BeloGatewayClient, owner_id: UUID
) -> None:
    ready = await payments.request_payment(_request(owner_id, "40"))
    assert ready.status is OperationStatus.PENDING_APPROVAL
    assert ready.decisions[-1].explanation.startswith(
        "Solicitud lista para tu aprobación: 40,00 USD a Netflix cumple tus"
    )
    assert await _usd_available(gateway, owner_id) == Decimal("300")

    approved = await payments.approve(owner_id, ready.id, note=None)

    assert approved.status is OperationStatus.EXECUTED
    assert approved.decisions[-1].explanation == (
        "Belo transfirió 40,00 USD a Netflix después de tu aprobación."
    )
    assert await _usd_available(gateway, owner_id) == Decimal("260")


async def test_review_waits_and_block_stops(payments: PaymentsService, owner_id: UUID) -> None:
    reviewed = await payments.request_payment(_request(owner_id, "80"))
    blocked = await payments.request_payment(_request(owner_id, "500"))
    assert reviewed.status is OperationStatus.PENDING_APPROVAL
    assert blocked.status is OperationStatus.BLOCKED


async def test_approval_executes_a_pending_payment(
    payments: PaymentsService, gateway: BeloGatewayClient, owner_id: UUID
) -> None:
    pending = await payments.request_payment(_request(owner_id, "80"))
    approved = await payments.approve(owner_id, pending.id, note="ok")
    assert approved.status is OperationStatus.EXECUTED
    assert approved.decisions[-1].actor is DecisionActor.HUMAN
    assert await _usd_available(gateway, owner_id) == Decimal("220")


async def test_approval_blocks_when_the_balance_fell(
    payments: PaymentsService, gateway: BeloGatewayClient, owner_id: UUID
) -> None:
    pending = await payments.request_payment(_request(owner_id, "80"))
    drain = TransferOrder(
        account_id=USD_ACCOUNT,
        counterparty="Rent",
        amount=Money(amount=Decimal("250"), currency=Currency.USD),
        reference=f"drain-{pending.id}",
    )
    await gateway.transfer(owner_id, drain)
    approved = await payments.approve(owner_id, pending.id, note=None)
    assert approved.status is OperationStatus.BLOCKED
    assert approved.decisions[-1].verdict is Verdict.BLOCK


async def test_concurrent_approvals_execute_once(payments: PaymentsService, owner_id: UUID) -> None:
    pending = await payments.request_payment(_request(owner_id, "80"))
    outcomes = await asyncio.gather(
        payments.approve(owner_id, pending.id, note=None),
        payments.approve(owner_id, pending.id, note=None),
        return_exceptions=True,
    )
    state_errors = [outcome for outcome in outcomes if isinstance(outcome, OperationStateError)]
    assert len(state_errors) == 1


async def test_reject_records_a_human_block(payments: PaymentsService, owner_id: UUID) -> None:
    pending = await payments.request_payment(_request(owner_id, "80"))
    rejected = await payments.reject(owner_id, pending.id, note="Not now")
    assert rejected.status is OperationStatus.REJECTED
    assert (
        rejected.decisions[-1].explanation == "Rechazaste transferir 80,00 USD a Netflix. Not now"
    )
    with pytest.raises(OperationStateError):
        await payments.approve(owner_id, pending.id, note=None)


async def test_a_request_over_the_monthly_budget_asks_for_a_review(
    payments: PaymentsService, owner_id: UUID
) -> None:
    for _ in range(2):
        spent = await payments.request_payment(_request(owner_id, "50"))
        await payments.approve(owner_id, spent.id, note=None)

    over_budget = await payments.request_payment(_request(owner_id, "60"))

    assert over_budget.status is OperationStatus.PENDING_APPROVAL
    reviewing = [
        result.rule_id
        for result in over_budget.decisions[-1].rule_results
        if result.effect is RuleEffect.REVIEW
    ]
    assert "P07" in reviewing


async def test_reconcile_settles_paid_and_releases_claimed_operations(
    pools: Pools, payments: PaymentsService, gateway: BeloGatewayClient, owner_id: UUID
) -> None:
    repository = PaymentsRepository(pools.product.sessionmaker)
    paid_but_unsettled = await repository.create(_request(owner_id, "10"))
    paid_but_unsettled = await repository.transition(paid_but_unsettled, OperationStatus.EXECUTING)
    await gateway.transfer(
        owner_id,
        TransferOrder(
            account_id=USD_ACCOUNT,
            counterparty="Netflix",
            amount=Money(amount=Decimal("10"), currency=Currency.USD),
            reference=str(paid_but_unsettled.id),
        ),
    )
    claimed = await payments.request_payment(_request(owner_id, "80"))
    await repository.claim(
        owner_id, claimed.id, OperationStatus.PENDING_APPROVAL, OperationStatus.APPROVING
    )
    await payments.reconcile_unfinished()
    settled = await payments.get_operation(owner_id, paid_but_unsettled.id)
    released = await payments.get_operation(owner_id, claimed.id)
    assert settled.status is OperationStatus.EXECUTED
    assert settled.transfer_id is not None
    assert released.status is OperationStatus.PENDING_APPROVAL


class RecordingMemory:
    def __init__(self) -> None:
        self.decisions: list[DecisionMemoryInput] = []

    def remember_decision_later(self, memory_input: DecisionMemoryInput) -> None:
        self.decisions.append(memory_input)


async def test_human_decisions_feed_memory(
    pools: Pools, gateway: BeloGatewayClient, owner_id: UUID
) -> None:
    memory = RecordingMemory()
    payments = PaymentsService(
        PaymentsRepository(pools.product.sessionmaker),
        PolicyClient(
            PolicyService(PolicyRepository(pools.product.sessionmaker), EventRecorder().client)
        ),
        AccountsClient(AccountsService(gateway, statements_client())),
        gateway,
        RealtimeClient(RealtimeService(InMemorySseBackend())),
        EventRecorder().client,
        memory,
    )
    approved = await payments.request_payment(_request(owner_id, "80"))
    rejected = await payments.request_payment(_request(owner_id, "70"))
    await payments.approve(owner_id, approved.id, note="Netflix is always fine")
    await payments.reject(owner_id, rejected.id, note=None)
    assert [decision.human_action for decision in memory.decisions] == ["approved", "rejected"]
    assert memory.decisions[0].note == "Netflix is always fine"
    assert "Por qué necesitó revisión: Revisa antes de aprobar" in memory.decisions[0].context


async def test_low_agent_confidence_waits_and_is_stored(
    payments: PaymentsService, owner_id: UUID
) -> None:
    unsure = _request(owner_id, "10").model_copy(update={"agent_confidence": Decimal("0.3")})
    pending = await payments.request_payment(unsure)
    assert pending.status is OperationStatus.PENDING_APPROVAL
    assert pending.request.agent_confidence == Decimal("0.30")
    reviewing_rules = [
        result.rule_id
        for result in pending.decisions[-1].rule_results
        if result.effect is RuleEffect.REVIEW
    ]
    assert reviewing_rules == ["P11"]
    approved = await payments.approve(owner_id, pending.id, note=None)
    assert approved.status is OperationStatus.EXECUTED


async def test_risk_signals_from_history_reach_the_explanation(
    pools: Pools, payments: PaymentsService, owner_id: UUID
) -> None:
    policy = PolicyService(PolicyRepository(pools.product.sessionmaker), EventRecorder().client)
    await policy.update(
        owner_id,
        DEFAULT_POLICY.model_copy(update={"risk": RiskSettings(review_threshold=Decimal("0.3"))}),
    )
    known = await payments.request_payment(_request(owner_id, "10"))
    known = await payments.approve(owner_id, known.id, note=None)
    new_merchant = _request(owner_id, "10").model_copy(update={"counterparty": "Corner Bakery"})
    pending = await payments.request_payment(new_merchant)
    assert known.status is OperationStatus.EXECUTED
    assert pending.status is OperationStatus.PENDING_APPROVAL
    risk = next(r for r in pending.decisions[-1].rule_results if r.rule_id == "P10")
    assert risk.score is not None and risk.score >= Decimal("0.35")
    assert "Primer pago a Corner Bakery en 30 días." in pending.decisions[-1].explanation
