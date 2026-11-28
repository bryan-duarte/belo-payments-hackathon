from typing import TYPE_CHECKING
from uuid import UUID

from contracts.payments import DecisionInput
from contracts.policy import AgentPolicy, AgentPolicyUpdate, RuleEvaluation

if TYPE_CHECKING:
    from modules.policy.service import PolicyService


class PolicyClient:
    def __init__(self, service: "PolicyService") -> None:
        self._service = service

    async def active(self, owner_id: UUID) -> AgentPolicy:
        return await self._service.active(owner_id)

    async def update(self, owner_id: UUID, update: AgentPolicyUpdate) -> AgentPolicy:
        return await self._service.update(owner_id, update)

    async def evaluate(self, decision_input: DecisionInput) -> RuleEvaluation:
        return await self._service.evaluate(decision_input)
