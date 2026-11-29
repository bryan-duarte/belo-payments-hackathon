from typing import TYPE_CHECKING
from uuid import UUID

from contracts.auth import CurrentUser, LoginRequest, NicknameAccount, TokenResponse

if TYPE_CHECKING:
    from modules.auth.service import AuthService


class AuthClient:
    def __init__(self, service: "AuthService") -> None:
        self._service = service

    async def login(self, request: LoginRequest) -> TokenResponse:
        return await self._service.login(request)

    async def user_from_token(self, token: str) -> CurrentUser:
        return await self._service.user_from_token(token)

    async def get_user(self, user_id: UUID) -> CurrentUser:
        return await self._service.get_user(user_id)

    async def list_user_ids(self) -> list[UUID]:
        return await self._service.list_user_ids()

    async def ensure_user_with_password(self, email: str, password: str) -> CurrentUser:
        return await self._service.ensure_user_with_password(email, password)

    async def ensure_nickname_user(self, nickname: str) -> NicknameAccount:
        return await self._service.ensure_nickname_user(nickname)

    async def create_demo_user(self) -> CurrentUser:
        return await self._service.create_demo_user()

    async def is_demo(self, user_id: UUID) -> bool:
        return await self._service.is_demo(user_id)

    def issue_token(self, user_id: UUID) -> TokenResponse:
        return self._service.issue_token(user_id)
