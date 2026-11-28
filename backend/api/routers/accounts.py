from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.accounts import AccountBalance

accounts_router = APIRouter(prefix="/accounts", tags=["accounts"])


@accounts_router.get("")
async def list_balances(user: CurrentUserDep, clients: ClientsDep) -> list[AccountBalance]:
    return await clients.accounts.balances(user.user_id)
