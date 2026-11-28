from datetime import UTC, datetime

from clients.agent import AgentClient
from clients.payments import PaymentsClient
from clients.policy import PolicyClient
from contracts.events import DomainEvent, DomainEventType
from core.logging_config import get_logger

logger = get_logger(__name__)

OPERATION_EVENT_TYPES = frozenset(
    {
        DomainEventType.OPERATION_PENDING_APPROVAL,
        DomainEventType.OPERATION_EXECUTED,
        DomainEventType.OPERATION_BLOCKED,
        DomainEventType.OPERATION_REJECTED,
    }
)
FINISHED_RUN_EVENT_TYPES = frozenset({DomainEventType.RUN_COMPLETED, DomainEventType.RUN_FAILED})


class AuditEvidence:
    """Looks up the full record behind an event, so the audit copy explains itself.

    An operation event gets the operation with every decision (verdict, rule results,
    explanation, policy version). A finished run gets every step (tool calls, model calls,
    summary). A policy event gets the active policy. The lookup happens when the relay copies
    the event, so `captured_at` says when the snapshot was taken.
    """

    def __init__(self, payments: PaymentsClient, agent: AgentClient, policy: PolicyClient) -> None:
        self._payments = payments
        self._agent = agent
        self._policy = policy

    async def collect(self, event: DomainEvent) -> dict[str, object]:
        try:
            snapshot = await self._snapshot(event)
        except Exception as error:
            logger.warning(
                "audit_evidence_unavailable", event_id=str(event.event_id), error=repr(error)
            )
            return {"unavailable": type(error).__name__, "captured_at": _now()}
        if snapshot is None:
            return {}
        return {**snapshot, "captured_at": _now()}

    async def _snapshot(self, event: DomainEvent) -> dict[str, object] | None:
        if event.type in OPERATION_EVENT_TYPES and event.subject_id is not None:
            operation = await self._payments.get_operation(event.owner_id, event.subject_id)
            return {"operation": operation.model_dump(mode="json")}
        if event.type in FINISHED_RUN_EVENT_TYPES and event.subject_id is not None:
            run = await self._agent.get_run(event.owner_id, event.subject_id)
            return {"run": run.model_dump(mode="json")}
        if event.type == DomainEventType.POLICY_UPDATED:
            policy = await self._policy.active(event.owner_id)
            return {"policy": policy.model_dump(mode="json")}
        return None


def _now() -> str:
    return datetime.now(UTC).isoformat()
