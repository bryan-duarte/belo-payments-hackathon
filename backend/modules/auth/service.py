import asyncio
import secrets
from uuid import UUID

from contracts.auth import (
    CurrentUser,
    LoginRequest,
    NicknameAccount,
    TokenResponse,
    UserCredentials,
    demo_email,
    nickname_email,
)
from core.config import JwtSettings
from core.logging_config import get_logger
from modules.auth import security
from modules.auth.errors import (
    EmailTakenError,
    InvalidCredentialsError,
    InvalidTokenError,
    NicknameTakenError,
    UserMissingError,
)
from modules.auth.repository import UsersRepository

logger = get_logger(__name__)


class AuthService:
    def __init__(self, repository: UsersRepository, jwt_settings: JwtSettings) -> None:
        self._repository = repository
        self._jwt_settings = jwt_settings

    async def login(self, request: LoginRequest) -> TokenResponse:
        user = await self._repository.get_by_email(request.email.lower())
        is_valid_login = user is not None and await asyncio.to_thread(
            security.verify_password, request.password, user.password_hash
        )
        if not is_valid_login:
            raise InvalidCredentialsError
        return self._issue_token(user.user_id)

    async def user_from_token(self, token: str) -> CurrentUser:
        user_id = security.decode_token(token, self._jwt_settings)
        user = await self._repository.get_by_id(user_id)
        if user is None:
            raise InvalidTokenError
        return _current_user(user)

    async def get_user(self, user_id: UUID) -> CurrentUser:
        user = await self._repository.get_by_id(user_id)
        if user is None:
            raise UserMissingError
        return _current_user(user)

    async def list_user_ids(self) -> list[UUID]:
        return await self._repository.list_ids()

    async def ensure_user_with_password(self, email: str, password: str) -> CurrentUser:
        normalized_email = email.lower()
        existing = await self._repository.get_by_email(normalized_email)
        if existing is not None:
            await self._sync_password(existing.user_id, existing.password_hash, password)
            return CurrentUser(user_id=existing.user_id, email=existing.email)
        try:
            user_id = await self._repository.insert(
                normalized_email, security.hash_password(password)
            )
        except EmailTakenError:
            concurrent_user = await self._repository.get_by_email(normalized_email)
            if concurrent_user is None:
                raise
            user_id = concurrent_user.user_id
        return CurrentUser(user_id=user_id, email=normalized_email)

    async def ensure_nickname_user(self, nickname: str) -> NicknameAccount:
        existing = await self._repository.get_by_nickname(nickname)
        if existing is not None:
            return NicknameAccount(user=_current_user(existing), is_new=False)
        unusable_password_hash = await asyncio.to_thread(
            security.hash_password, secrets.token_urlsafe(32)
        )
        try:
            user_id = await self._repository.insert_nickname_user(
                nickname, nickname_email(nickname), unusable_password_hash
            )
        except NicknameTakenError:
            concurrent_user = await self._repository.get_by_nickname(nickname)
            if concurrent_user is None:
                raise
            return NicknameAccount(user=_current_user(concurrent_user), is_new=False)
        logger.info("nickname_user_created", user_id=str(user_id), nickname=nickname)
        user = CurrentUser(user_id=user_id, email=nickname_email(nickname), nickname=nickname)
        return NicknameAccount(user=user, is_new=True)

    async def create_demo_user(self) -> CurrentUser:
        """A fresh account whose every connection is simulated. Its password is never used."""
        email = demo_email(f"juez-{secrets.token_hex(4)}")
        unusable_password_hash = await asyncio.to_thread(
            security.hash_password, secrets.token_urlsafe(32)
        )
        user_id = await self._repository.insert_demo_user(email, unusable_password_hash)
        logger.info("demo_user_created", user_id=str(user_id))
        return CurrentUser(user_id=user_id, email=email, is_demo=True)

    async def is_demo(self, user_id: UUID) -> bool:
        return await self._repository.is_demo(user_id)

    def issue_token(self, user_id: UUID) -> TokenResponse:
        return self._issue_token(user_id)

    async def _sync_password(self, user_id: UUID, password_hash: str, password: str) -> None:
        if security.verify_password(password, password_hash):
            return
        await self._repository.set_password_hash(user_id, security.hash_password(password))
        logger.warning("user_password_synced", user_id=str(user_id))

    def _issue_token(self, user_id: UUID) -> TokenResponse:
        access_token = security.encode_token(user_id, self._jwt_settings)
        return TokenResponse(access_token=access_token)


def _current_user(user: UserCredentials) -> CurrentUser:
    return CurrentUser(
        user_id=user.user_id, email=user.email, nickname=user.nickname, is_demo=user.is_demo
    )
