from collections.abc import Awaitable, Callable
from uuid import UUID

from clients.auth import AuthClient
from contracts.auth import AuthConfig, TokenResponse
from core.logging_config import get_logger
from modules.demo_access.errors import DemoModeDisabledError, OpenSignupDisabledError

logger = get_logger(__name__)

DemoBankSeeder = Callable[[UUID], Awaitable[None]]


class DemoAccessService:
    """The judges' shortcut: an @nickname opens its own account and simulated bank.

    Off unless BELO_DEMO__OPEN_SIGNUP is true. Anyone who types a nickname gets that
    account, which is acceptable only because every bank here is simulated.
    """

    def __init__(
        self,
        open_signup: bool,
        auth: AuthClient,
        seed_bank: DemoBankSeeder,
        demo_mode: bool = False,
        seed_demo_bank: DemoBankSeeder | None = None,
    ) -> None:
        self._open_signup = open_signup
        self._demo_mode = demo_mode
        self._auth = auth
        self._seed_bank = seed_bank
        self._seed_demo_bank = seed_demo_bank or seed_bank

    def config(self) -> AuthConfig:
        return AuthConfig(open_signup=self._open_signup, demo_mode=self._demo_mode)

    async def enter(self, nickname: str) -> TokenResponse:
        if not self._open_signup:
            raise OpenSignupDisabledError
        account = await self._auth.ensure_nickname_user(nickname)
        if account.is_new:
            await self._seed_bank(account.user.user_id)
            logger.info("judge_bank_opened", user_id=str(account.user.user_id))
        return self._auth.issue_token(account.user.user_id)

    async def enter_demo(self) -> TokenResponse:
        """A fresh account where Gmail, WhatsApp, Belo and the statements are simulated."""
        if not self._demo_mode:
            raise DemoModeDisabledError
        user = await self._auth.create_demo_user()
        await self._seed_demo_bank(user.user_id)
        logger.info("demo_account_opened", user_id=str(user.user_id))
        return self._auth.issue_token(user.user_id)
