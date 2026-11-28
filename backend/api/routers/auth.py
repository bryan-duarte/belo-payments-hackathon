from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.auth import CurrentUser, LoginRequest, TokenResponse

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/login")
async def login(request: LoginRequest, clients: ClientsDep) -> TokenResponse:
    return await clients.auth.login(request)


@auth_router.get("/me")
async def me(user: CurrentUserDep) -> CurrentUser:
    return user
