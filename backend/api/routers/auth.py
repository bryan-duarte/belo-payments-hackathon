from fastapi import APIRouter

from api.deps import ClientsDep, CurrentUserDep
from contracts.auth import (
    AuthConfig,
    CurrentUser,
    LoginRequest,
    NicknameLoginRequest,
    TokenResponse,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/login")
async def login(request: LoginRequest, clients: ClientsDep) -> TokenResponse:
    return await clients.auth.login(request)


@auth_router.get("/me")
async def me(user: CurrentUserDep) -> CurrentUser:
    return user


@auth_router.get("/config")
async def auth_config(clients: ClientsDep) -> AuthConfig:
    return clients.demo_access.config()


@auth_router.post("/nickname")
async def nickname_login(request: NicknameLoginRequest, clients: ClientsDep) -> TokenResponse:
    return await clients.demo_access.enter(request.nickname)


@auth_router.post("/demo")
async def demo_login(clients: ClientsDep) -> TokenResponse:
    """Opens a fresh demo account: every sensitive connection in it is simulated."""
    return await clients.demo_access.enter_demo()
