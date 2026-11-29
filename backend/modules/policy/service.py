from uuid import UUID

from clients.events import EventsClient
from contracts.events import DomainEvent, DomainEventType
from contracts.payments import DecisionInput
from contracts.policy import DEFAULT_POLICY, AgentPolicy, AgentPolicyUpdate, RuleEvaluation
from core.logging_config import get_logger
from modules.policy import rules
from modules.policy.errors import PolicyVersionConflictError
from modules.policy.repository import PolicyRepository

logger = get_logger(__name__)


class PolicyService:
    def __init__(self, repository: PolicyRepository, events: EventsClient) -> None:
        self._repository = repository
        self._events = events

    async def active(self, owner_id: UUID) -> AgentPolicy:
        policy = await self._repository.active(owner_id)
        if policy is not None:
            return policy
        return await self._publish_default(owner_id)

    async def update(self, owner_id: UUID, update: AgentPolicyUpdate) -> AgentPolicy:
        normalized_update = update.model_copy(
            update={
                "blocked_counterparties": frozenset(
                    rules.normalize_counterparty(counterparty)
                    for counterparty in update.blocked_counterparties
                )
            }
        )
        policy = await self._repository.publish(owner_id, normalized_update)
        logger.info("agent_policy_published", owner_id=str(owner_id), version=policy.version)
        await self._events.publish(
            DomainEvent(
                type=DomainEventType.POLICY_UPDATED,
                owner_id=owner_id,
                subject_id=policy.id,
                summary=f"Publicaste la versión {policy.version} de las reglas del agente.",
                payload={"policy_id": str(policy.id), "version": policy.version},
            )
        )
        return policy

    async def evaluate(self, decision_input: DecisionInput) -> RuleEvaluation:
        return rules.decide(decision_input)

    async def _publish_default(self, owner_id: UUID) -> AgentPolicy:
        try:
            return await self._repository.publish(owner_id, DEFAULT_POLICY)
        except PolicyVersionConflictError:
            concurrent_policy = await self._repository.active(owner_id)
            if concurrent_policy is None:
                raise
            return concurrent_policy
