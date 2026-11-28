from uuid import UUID

from contracts.gmail import GmailConnectionState, GmailConnectionStatus, GmailConnectStart
from core.config import ComposioSettings
from core.logging_config import get_logger
from modules.mail_gateway import gmail_payloads
from modules.mail_gateway.errors import (
    GmailAlreadyConnectedError,
    GmailNotConnectedError,
    GmailProviderError,
)
from modules.mail_gateway.port import GmailProvider
from modules.mail_gateway.repository import GmailConnectionsRepository, StoredGmailConnection

logger = get_logger(__name__)

GET_PROFILE_TOOL = "GMAIL_GET_PROFILE"
CURRENT_MAILBOX_USER = "me"
PROVIDER_STATUSES = {
    "ACTIVE": GmailConnectionStatus.ACTIVE,
    "INITIALIZING": GmailConnectionStatus.INITIATED,
    "INITIATED": GmailConnectionStatus.INITIATED,
    "FAILED": GmailConnectionStatus.FAILED,
    "EXPIRED": GmailConnectionStatus.EXPIRED,
    "INACTIVE": GmailConnectionStatus.EXPIRED,
    "REVOKED": GmailConnectionStatus.EXPIRED,
}
DISCONNECTED_STATE = GmailConnectionState(
    status=GmailConnectionStatus.DISCONNECTED, email_address=None, connected_at=None
)


class GmailService:
    """Connects a user's Gmail through Composio and reads it for the backend."""

    def __init__(
        self,
        provider: GmailProvider,
        repository: GmailConnectionsRepository,
        settings: ComposioSettings,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._settings = settings

    async def start_connect(self, owner_id: UUID) -> GmailConnectStart:
        stored = await self._repository.by_owner(owner_id)
        if stored is not None and stored.status == GmailConnectionStatus.ACTIVE:
            raise GmailAlreadyConnectedError
        if not self._settings.gmail_auth_config_id:
            raise GmailProviderError("link", "BELO_COMPOSIO__GMAIL_AUTH_CONFIG_ID is not set")
        connected_account_id, redirect_url = await self._provider.link(
            str(owner_id), self._settings.gmail_auth_config_id, self._settings.callback_url
        )
        await self._repository.upsert_initiated(owner_id, connected_account_id)
        logger.info("gmail_connect_started", owner_id=str(owner_id))
        return GmailConnectStart(redirect_url=redirect_url)

    async def confirm(self, owner_id: UUID, connected_account_id: str) -> GmailConnectionState:
        stored = await self._repository.by_owner(owner_id)
        if stored is None or stored.connected_account_id != connected_account_id:
            logger.warning("gmail_confirm_rejected", owner_id=str(owner_id))
            raise GmailNotConnectedError
        if stored.status == GmailConnectionStatus.ACTIVE and stored.trigger_id:
            return _state(stored)
        provider_status = await self._provider.account_status(connected_account_id)
        status = PROVIDER_STATUSES.get(provider_status, GmailConnectionStatus.FAILED)
        if status != GmailConnectionStatus.ACTIVE:
            await self._repository.mark_status(owner_id, status)
            return await self.status(owner_id)
        email_address = await self._email_address(owner_id, connected_account_id)
        if stored.trigger_id is None:
            trigger_id = await self._provider.create_trigger(
                str(owner_id), connected_account_id, self._settings.trigger_label
            )
            await self._repository.set_trigger(owner_id, trigger_id)
        await self._repository.mark_status(owner_id, GmailConnectionStatus.ACTIVE, email_address)
        logger.info("gmail_connected", owner_id=str(owner_id))
        return await self.status(owner_id)

    async def status(self, owner_id: UUID) -> GmailConnectionState:
        stored = await self._repository.by_owner(owner_id)
        return _state(stored) if stored is not None else DISCONNECTED_STATE

    async def disconnect(self, owner_id: UUID) -> None:
        stored = await self._repository.by_owner(owner_id)
        if stored is None:
            return
        try:
            await self._provider.delete_account(stored.connected_account_id)
        except GmailProviderError:
            logger.warning("gmail_provider_delete_failed", owner_id=str(owner_id), exc_info=True)
        await self._repository.delete(owner_id)
        logger.info("gmail_disconnected", owner_id=str(owner_id))

    async def _email_address(self, owner_id: UUID, connected_account_id: str) -> str | None:
        profile = await self._provider.execute(
            GET_PROFILE_TOOL, {"user_id": CURRENT_MAILBOX_USER}, str(owner_id), connected_account_id
        )
        return gmail_payloads.profile_email(profile)


def _state(stored: StoredGmailConnection) -> GmailConnectionState:
    return GmailConnectionState(
        status=stored.status,
        email_address=stored.email_address,
        connected_at=stored.connected_at,
    )
