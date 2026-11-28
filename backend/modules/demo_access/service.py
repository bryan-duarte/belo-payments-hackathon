from collections.abc import Awaitable, Callable
from uuid import UUID

from clients.auth import AuthClient
from contracts.auth import AuthConfig, TokenResponse
from core.logging_config import get_logger
from modules.demo_access.errors import OpenSignupDisabledError

logger = get_logger(__name__)

DemoBankSeeder = Callable[[UUID], Awaitable[None]]


class DemoAccessService:
    """The judges' shortcut: an @nickname opens its own account and simulated bank.

    Off unless BELO_DEMO__OPEN_SIGNUP is true. Anyone who types a nickname gets that
    account, which is acceptable only because every bank here is simulated.
    """

    def __init__(self, open_signup: bool, auth: AuthClient, seed_bank: DemoBankSeeder) -> None:
        self._open_signup = open_signup
        self._auth = auth
        self._seed_bank = seed_bank

    def config(self) -> AuthConfig:
        return AuthConfig(open_signup=self._open_signup)

    async def enter(self, nickname: str) -> TokenResponse:
        if not self._open_signup:
            raise OpenSignupDisabledError
        account = await self._auth.ensure_nickname_user(nickname)
        if account.is_new:
            await self._seed_bank(account.user.user_id)
            logger.info("judge_bank_opened", user_id=str(account.user.user_id))
        return self._auth.issue_token(account.user.user_id)
