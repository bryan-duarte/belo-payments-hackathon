from datetime import UTC, datetime
from uuid import UUID

from clients.accounts import AccountsClient
from clients.belo_gateway import BeloGatewayClient
from clients.policy import PolicyClient
from clients.realtime import RealtimeClient
from contracts.belo import TransferFailure, TransferOrder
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
from modules.payments.explain import (
    INSUFFICIENT_FUNDS_REASON,
    explain,
    explain_execution_failure,
    explain_rejection,
)
from modules.payments.repository import PaymentsRepository

logger = get_logger(__name__)

REVIEW_WAIVED_EFFECTS = frozenset({RuleEffect.REVIEW})
NO_WAIVED_EFFECTS: frozenset[RuleEffect] = frozenset()
UNKNOWN_ACCOUNT_REASON = "The account does not exist or holds another currency."
TRANSFER_FAILURE_REASONS = {
    TransferFailure.INSUFFICIENT_FUNDS: INSUFFICIENT_FUNDS_REASON,
    TransferFailure.ACCOUNT_NOT_FOUND: UNKNOWN_ACCOUNT_REASON,
    TransferFailure.CURRENCY_MISMATCH: UNKNOWN_ACCOUNT_REASON,
}
APPROVALS_EVENT_TYPE = "operation_updated"
VERDICT_STATUSES = {
    Verdict.REVIEW: OperationStatus.PENDING_APPROVAL,
    Verdict.BLOCK: OperationStatus.BLOCKED,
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
    ) -> None:
        self._repository = repository
        self._policy = policy
        self._accounts = accounts
        self._gateway = gateway
        self._realtime = realtime

    async def request_payment(self, request: PaymentRequest) -> OperationRecord:
        operation = await self._repository.create(request)
        return await self._evaluate_and_act(operation, DecisionActor.AGENT, NO_WAIVED_EFFECTS)

    async def approve(
        self, owner_id: UUID, operation_id: UUID, note: str | None
    ) -> OperationRecord:
        operation = await self._repository.claim(
            owner_id,
            operation_id,
            expected=OperationStatus.PENDING_APPROVAL,
            target=OperationStatus.APPROVING,
        )
        return await self._evaluate_and_act(
            operation, DecisionActor.HUMAN, REVIEW_WAIVED_EFFECTS, note
        )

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
        return rejected

    async def list_operations(
        self, owner_id: UUID, status: OperationStatus | None
    ) -> list[OperationRecord]:
        return await self._repository.list_for_owner(owner_id, status)

    async def get_operation(self, owner_id: UUID, operation_id: UUID) -> OperationRecord:
        return await self._repository.get(owner_id, operation_id)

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
        decision_input = DecisionInput(
            request=operation.request,
            policy=policy,
            balance=balance,
            month_spent=await self._repository.month_spent(
                operation.owner_id, operation.request.amount.currency
            ),
            waived_effects=waived,
        )
        evaluation = await self._policy.evaluate(decision_input)
        if evaluation.verdict is Verdict.EXECUTE:
            return await self._execute(operation, evaluation, policy, actor, note)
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

    async def _announce(self, operation: OperationRecord) -> None:
        await self._realtime.publish(
            RealtimeEvent(
                channel=approvals_channel(operation.owner_id),
                type=APPROVALS_EVENT_TYPE,
                payload={"operation_id": str(operation.id), "status": operation.status.value},
                at=datetime.now(UTC),
            )
        )
