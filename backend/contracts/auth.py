from uuid import UUID

from pydantic import EmailStr, Field

from contracts._base import ApiModel, StrictModel


class UserCredentials(StrictModel):
    user_id: UUID
    email: str
    password_hash: str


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
