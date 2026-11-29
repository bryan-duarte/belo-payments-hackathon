from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from contracts._base import ApiModel, StrictModel


class UserCredentials(StrictModel):
    user_id: UUID
    email: str
    password_hash: str
    nickname: str | None = None
    is_demo: bool = False


BCRYPT_MAX_PASSWORD_BYTES = 72


class LoginRequest(ApiModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=BCRYPT_MAX_PASSWORD_BYTES)


class TokenResponse(ApiModel):
    access_token: str
    token_type: str = "bearer"


class CurrentUser(ApiModel):
    user_id: UUID
    email: str
    nickname: str | None = None
    is_demo: bool = False


NICKNAME_PATTERN = r"^[a-z0-9_]{3,20}$"
NICKNAME_EMAIL_DOMAIN = "judges.belo.demo"


class NicknameLoginRequest(ApiModel):
    nickname: str = Field(pattern=NICKNAME_PATTERN)

    @field_validator("nickname", mode="before")
    @classmethod
    def _normalize(cls, nickname: object) -> object:
        if not isinstance(nickname, str):
            return nickname
        return nickname.strip().removeprefix("@").lower()


class NicknameAccount(ApiModel):
    user: CurrentUser
    is_new: bool


class AuthConfig(ApiModel):
    open_signup: bool
    demo_mode: bool = False


DEMO_EMAIL_DOMAIN = "demo.kalendium.app"


def demo_email(handle: str) -> str:
    return f"{handle}@{DEMO_EMAIL_DOMAIN}"


def nickname_email(nickname: str) -> str:
    return f"{nickname}@{NICKNAME_EMAIL_DOMAIN}"
