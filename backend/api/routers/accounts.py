from typing import Annotated

from fastapi import APIRouter, Query

from api.deps import ClientsDep, CurrentUserDep
from contracts.accounts import AccountBalance
from contracts.belo import BeloTransaction

accounts_router = APIRouter(prefix="/accounts", tags=["accounts"])

MAX_HISTORY_DAYS = 90
DEFAULT_HISTORY_DAYS = 30


@accounts_router.get("")
async def list_balances(user: CurrentUserDep, clients: ClientsDep) -> list[AccountBalance]:
    return await clients.accounts.balances(user.user_id)


@accounts_router.get("/transactions")
async def list_transactions(
    user: CurrentUserDep,
    clients: ClientsDep,
    days: Annotated[int, Query(ge=1, le=MAX_HISTORY_DAYS)] = DEFAULT_HISTORY_DAYS,
) -> list[BeloTransaction]:
    return await clients.accounts.transactions(user.user_id, days)
