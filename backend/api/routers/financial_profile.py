from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.financial_memory import FinancialProfile, GenerationMode, GenerationReport

financial_profile_router = APIRouter(prefix="/financial-profile", tags=["financial-profile"])


@financial_profile_router.get("")
async def get_financial_profile(user: CurrentUserDep, clients: ClientsDep) -> FinancialProfile:
    return await clients.financial_memory.profile(user.user_id)


@financial_profile_router.post("/regenerate")
async def regenerate_financial_profile(
    user: CurrentUserDep, clients: ClientsDep, mode: GenerationMode = GenerationMode.BACKFILL
) -> GenerationReport:
    return await clients.financial_memory.generate(user.user_id, mode)
