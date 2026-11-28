from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.policy import AgentPolicy, AgentPolicyUpdate

policy_router = APIRouter(prefix="/policy", tags=["policy"])


@policy_router.get("")
async def get_policy(user: CurrentUserDep, clients: ClientsDep) -> AgentPolicy:
    return await clients.policy.active(user.user_id)


@policy_router.put("")
async def update_policy(
    body: AgentPolicyUpdate, user: CurrentUserDep, clients: ClientsDep
) -> AgentPolicy:
    return await clients.policy.update(user.user_id, body)
