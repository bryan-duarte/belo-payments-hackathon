import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime
from uuid import UUID

from clients.accounts import AccountsClient
from clients.belo_gateway import BeloGatewayClient
from clients.events import EventsClient
from clients.memory import MemoryClient
from clients.policy import PolicyClient
from clients.realtime import RealtimeClient
from contracts.belo import TransferFailure, TransferOrder
from contracts.events import DomainEvent, DomainEventType
from contracts.memory import DecisionMemoryInput, HumanAction
from contracts.payments import (
    DecisionActor,
    DecisionDraft,
    DecisionInput,
    OperationRecord,
    OperationStatus,
    PaymentRequest,
)
from contracts.policy import AgentPolicy, RuleEffect, RuleEvaluation, Verdict
from contracts.realtime import RealtimeEvent
from core.logging_config import get_logger
from core.money_format import format_money
from modules.payments.explain import (
    INSUFFICIENT_FUNDS_REASON,
    UNFINISHED_OPERATION_REASON,
    explain,
    explain_execution_failure,
    explain_ready,
    explain_recovered_execution,
    explain_rejection,
)
from modules.payments.repository import PaymentsRepository

logger = get_logger(__name__)

REVIEW_WAIVED_EFFECTS = frozenset({RuleEffect.REVIEW})
NO_WAIVED_EFFECTS: frozenset[RuleEffect] = frozenset()
UNKNOWN_ACCOUNT_REASON = "La cuenta no existe o es en otra moneda."
TRANSFER_FAILURE_REASONS = {
    TransferFailure.INSUFFICIENT_FUNDS: INSUFFICIENT_FUNDS_REASON,
    TransferFailure.ACCOUNT_NOT_FOUND: UNKNOWN_ACCOUNT_REASON,
    TransferFailure.CURRENCY_MISMATCH: UNKNOWN_ACCOUNT_REASON,
}
RISK_HISTORY_DAYS = 30
APPROVALS_EVENT_TYPE = "operation_updated"
VERDICT_STATUSES = {
    Verdict.REVIEW: OperationStatus.PENDING_APPROVAL,
    Verdict.BLOCK: OperationStatus.BLOCKED,
}
STATUS_EVENT_TYPES = {
    OperationStatus.PENDING_APPROVAL: DomainEventType.OPERATION_PENDING_APPROVAL,
    OperationStatus.EXECUTED: DomainEventType.OPERATION_EXECUTED,
    OperationStatus.BLOCKED: DomainEventType.OPERATION_BLOCKED,
    OperationStatus.REJECTED: DomainEventType.OPERATION_REJECTED,
}


def approvals_channel(owner_id: UUID) -> str:
    return f"approvals:{owner_id}"


class PaymentsService:
    def __init__(
        self,
        repository: PaymentsRepository,
        policy: PolicyClient,
        accounts: AccountsClient,
        gateway: BeloGatewayClient,
        realtime: RealtimeClient,
        events: EventsClient,
        memory: MemoryClient | None = None,
    ) -> None:
        self._repository = repository
        self._policy = policy
        self._accounts = accounts
        self._gateway = gateway
        self._realtime = realtime
        self._events = events
        self._memory = memory
        self._in_flight: set[asyncio.Task[OperationRecord]] = set()

    async def request_payment(self, request: PaymentRequest) -> OperationRecord:
        operation = await self._repository.create(request)
        return await self._run_to_completion(
            self._decide_for_owner(operation, DecisionActor.AGENT, NO_WAIVED_EFFECTS)
        )

    async def approve(
        self, owner_id: UUID, operation_id: UUID, note: str | None
    ) -> OperationRecord:
        operation = await self._repository.claim(
            owner_id,
            operation_id,
            expected=OperationStatus.PENDING_APPROVAL,
            target=OperationStatus.APPROVING,
        )
        approved = await self._run_to_completion(self._approve_claimed(operation, note))
        self._remember_human_decision(approved, "approved", note)
        return approved

    async def reject(self, owner_id: UUID, operation_id: UUID, note: str | None) -> OperationRecord:
        operation = await self._repository.get(owner_id, operation_id)
        rejection = DecisionDraft(
            actor=DecisionActor.HUMAN,
            verdict=Verdict.BLOCK,
            rule_results=[],
            explanation=explain_rejection(operation.request, note),
            policy_id=None,
            policy_version=None,
            note=note,
        )
        rejected = await self._repository.settle(
            operation, OperationStatus.PENDING_APPROVAL, OperationStatus.REJECTED, rejection
        )
        await self._announce(rejected)
        self._remember_human_decision(rejected, "rejected", note)
        return rejected

    async def list_operations(
        self, owner_id: UUID, status: OperationStatus | None
    ) -> list[OperationRecord]:
        return await self._repository.list_for_owner(owner_id, status)

    async def get_operation(self, owner_id: UUID, operation_id: UUID) -> OperationRecord:
        return await self._repository.get(owner_id, operation_id)

    async def reconcile_unfinished(self) -> int:
        unfinished_operations = await self._repository.list_unfinished()
        for operation in unfinished_operations:
            await self._reconcile(operation)
        if unfinished_operations:
            logger.warning("payments_reconciled", count=len(unfinished_operations))
        return len(unfinished_operations)

    async def _run_to_completion(
        self, decision: Coroutine[object, object, OperationRecord]
    ) -> OperationRecord:
        decision_task = asyncio.ensure_future(decision)
        self._in_flight.add(decision_task)
        decision_task.add_done_callback(self._in_flight.discard)
        return await asyncio.shield(decision_task)

    async def _approve_claimed(
        self, operation: OperationRecord, note: str | None
    ) -> OperationRecord:
        try:
            return await self._decide_for_owner(
                operation, DecisionActor.HUMAN, REVIEW_WAIVED_EFFECTS, note
            )
        except Exception:
            logger.exception("payment_approval_failed", operation_id=str(operation.id))
            await self._repository.transition(operation, OperationStatus.PENDING_APPROVAL)
            raise

    async def _decide_for_owner(
        self,
        operation: OperationRecord,
        actor: DecisionActor,
        waived: frozenset[RuleEffect],
        note: str | None = None,
    ) -> OperationRecord:
        async with self._repository.owner_lock(operation.owner_id):
            return await self._evaluate_and_act(operation, actor, waived, note)

    async def _reconcile(self, operation: OperationRecord) -> None:
        policy = await self._policy.active(operation.owner_id)
        if operation.status is OperationStatus.APPROVING:
            await self._repository.transition(operation, OperationStatus.PENDING_APPROVAL)
            return
        receipt = await self._gateway.find_transfer(operation.owner_id, str(operation.id))
        if receipt is None:
            await self._block_by_system(operation, policy, UNFINISHED_OPERATION_REASON)
            return
        recovered = DecisionDraft(
            actor=DecisionActor.SYSTEM,
            verdict=Verdict.EXECUTE,
            rule_results=[],
            explanation=explain_recovered_execution(operation.request),
            policy_id=policy.id,
            policy_version=policy.version,
            note=None,
        )
        await self._repository.settle(
            operation,
            operation.status,
            OperationStatus.EXECUTED,
            recovered,
            transfer_id=receipt.transfer_id,
        )

    async def _evaluate_and_act(
        self,
        operation: OperationRecord,
        actor: DecisionActor,
        waived: frozenset[RuleEffect],
        note: str | None = None,
    ) -> OperationRecord:
        policy = await self._policy.active(operation.owner_id)
        balance = await self._accounts.find_balance(
            operation.owner_id, operation.request.account_id
        )
        if balance is None:
            return await self._block_by_system(operation, policy, UNKNOWN_ACCOUNT_REASON)
        owner_id = operation.owner_id
        currency = operation.request.amount.currency
        decision_input = DecisionInput(
            request=operation.request,
            policy=policy,
            balance=balance,
            month_spent=await self._repository.month_spent(owner_id, currency),
            day_spent=await self._repository.day_spent(owner_id, currency),
            history=tuple(await self._accounts.transactions(owner_id, RISK_HISTORY_DAYS)),
            requested_at=operation.created_at,
            waived_effects=waived,
        )
        evaluation = await self._policy.evaluate(decision_input)
        if evaluation.verdict is Verdict.EXECUTE and actor is DecisionActor.HUMAN:
            return await self._execute(operation, evaluation, policy, actor, note)
        if evaluation.verdict is Verdict.EXECUTE:
            # The agent never moves money: a request that passes every rule waits for the user.
            return await self._ready_for_approval(operation, evaluation, policy, actor)
        return await self._hold_or_block(operation, evaluation, policy, actor, note)

    async def _ready_for_approval(
        self,
        operation: OperationRecord,
        evaluation: RuleEvaluation,
        policy: AgentPolicy,
        actor: DecisionActor,
    ) -> OperationRecord:
        draft = DecisionDraft(
            actor=actor,
            verdict=Verdict.REVIEW,
            rule_results=evaluation.results,
            explanation=explain_ready(evaluation.results, operation.request),
            policy_id=policy.id,
            policy_version=policy.version,
            note=None,
        )
        settled = await self._repository.settle(
            operation, operation.status, OperationStatus.PENDING_APPROVAL, draft
        )
        await self._announce(settled)
        return settled

    async def _hold_or_block(
        self,
        operation: OperationRecord,
        evaluation: RuleEvaluation,
        policy: AgentPolicy,
        actor: DecisionActor,
        note: str | None,
    ) -> OperationRecord:
        draft = self._draft(operation, evaluation, policy, actor, note)
        settled = await self._repository.settle(
            operation, operation.status, VERDICT_STATUSES[evaluation.verdict], draft
        )
        await self._announce(settled)
        return settled

    async def _execute(
        self,
        operation: OperationRecord,
        evaluation: RuleEvaluation,
        policy: AgentPolicy,
        actor: DecisionActor,
        note: str | None,
    ) -> OperationRecord:
        order = TransferOrder(
            account_id=operation.request.account_id,
            counterparty=operation.request.counterparty,
            amount=operation.request.amount,
            reference=str(operation.id),
        )
        operation = await self._repository.transition(operation, OperationStatus.EXECUTING)
        transfer = await self._gateway.transfer(operation.owner_id, order)
        if transfer.receipt is None:
            failure_reason = TRANSFER_FAILURE_REASONS[transfer.failure]
            return await self._block_by_system(operation, policy, failure_reason)
        draft = self._draft(operation, evaluation, policy, actor, note)
        executed = await self._repository.settle(
            operation,
            operation.status,
            OperationStatus.EXECUTED,
            draft,
            transfer_id=transfer.receipt.transfer_id,
        )
        logger.info("payment_executed", operation_id=str(operation.id), actor=actor.value)
        await self._announce(executed)
        return executed

    async def _block_by_system(
        self, operation: OperationRecord, policy: AgentPolicy, reason: str
    ) -> OperationRecord:
        draft = DecisionDraft(
            actor=DecisionActor.SYSTEM,
            verdict=Verdict.BLOCK,
            rule_results=[],
            explanation=explain_execution_failure(operation.request, reason),
            policy_id=policy.id,
            policy_version=policy.version,
            note=None,
        )
        blocked = await self._repository.settle(
            operation, operation.status, OperationStatus.BLOCKED, draft
        )
        logger.warning("payment_blocked_by_system", operation_id=str(operation.id), reason=reason)
        await self._announce(blocked)
        return blocked

    def _draft(
        self,
        operation: OperationRecord,
        evaluation: RuleEvaluation,
        policy: AgentPolicy,
        actor: DecisionActor,
        note: str | None,
    ) -> DecisionDraft:
        return DecisionDraft(
            actor=actor,
            verdict=evaluation.verdict,
            rule_results=evaluation.results,
            explanation=explain(evaluation.verdict, evaluation.results, operation.request, actor),
            policy_id=policy.id,
            policy_version=policy.version,
            note=note,
        )

    def _remember_human_decision(
        self, operation: OperationRecord, action: HumanAction, note: str | None
    ) -> None:
        if self._memory is None:
            return
        self._memory.remember_decision_later(
            DecisionMemoryInput(
                owner_id=operation.owner_id,
                operation_id=operation.id,
                counterparty=operation.request.counterparty,
                human_action=action,
                note=note,
                context=_review_context(operation),
                decided_at=datetime.now(UTC),
            )
        )

    async def _announce(self, operation: OperationRecord) -> None:
        await self._realtime.publish(
            RealtimeEvent(
                channel=approvals_channel(operation.owner_id),
                type=APPROVALS_EVENT_TYPE,
                payload={"operation_id": str(operation.id), "status": operation.status.value},
                at=datetime.now(UTC),
            )
        )
        event_type = STATUS_EVENT_TYPES.get(operation.status)
        if event_type is not None:
            await self._events.publish(operation_event(event_type, operation))


def operation_event(event_type: DomainEventType, operation: OperationRecord) -> DomainEvent:
    request = operation.request
    summary = operation.decisions[-1].explanation if operation.decisions else event_type.value
    return DomainEvent(
        type=event_type,
        owner_id=operation.owner_id,
        subject_id=operation.id,
        summary=summary,
        payload={
            "operation_id": str(operation.id),
            "run_id": str(operation.run_id) if operation.run_id else None,
            "status": operation.status.value,
            "counterparty": request.counterparty,
            "amount": str(request.amount.amount),
            "currency": request.amount.currency.value,
            "account_id": request.account_id,
        },
    )


def _review_context(operation: OperationRecord) -> str:
    request = operation.request
    review = next(
        (
            decision
            for decision in reversed(operation.decisions)
            if decision.verdict is Verdict.REVIEW
        ),
        None,
    )
    why_review = review.explanation if review else "Las reglas pidieron revisión humana."
    return (
        f"Pago: {format_money(request.amount)} a {request.counterparty}.\n"
        f"Motivo que dio el asistente: {request.reason or '(ninguno)'}\n"
        f"Por qué necesitó revisión: {why_review}"
    )
