from collections.abc import Mapping
from uuid import UUID

from contracts.gmail import (
    GmailConnectionState,
    GmailConnectionStatus,
    GmailConnectStart,
    MailAttachment,
    MailMessage,
    MailTriggerEvent,
    McpEndpoint,
)
from core.config import ComposioSettings
from core.logging_config import get_logger
from modules.mail_gateway import gmail_payloads
from modules.mail_gateway.errors import (
    GmailAlreadyConnectedError,
    GmailNotConnectedError,
    GmailProviderError,
    WebhookSignatureError,
)
from modules.mail_gateway.port import GmailProvider
from modules.mail_gateway.repository import GmailConnectionsRepository, StoredGmailConnection

logger = get_logger(__name__)

GET_PROFILE_TOOL = "GMAIL_GET_PROFILE"
FETCH_EMAILS_TOOL = "GMAIL_FETCH_EMAILS"
FETCH_MESSAGE_TOOL = "GMAIL_FETCH_MESSAGE_BY_MESSAGE_ID"
GET_ATTACHMENT_TOOL = "GMAIL_GET_ATTACHMENT"
NEW_MESSAGE_TRIGGER = "GMAIL_NEW_GMAIL_MESSAGE"
FULL_MESSAGE_FORMAT = "full"
DEFAULT_SEARCH_RESULTS = 50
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
        max_attachment_bytes: int,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._settings = settings
        self._max_attachment_bytes = max_attachment_bytes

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

    async def search(
        self, owner_id: UUID, query: str, page_size: int = DEFAULT_SEARCH_RESULTS
    ) -> list[MailMessage]:
        """Every message that matches the query: it reads all the result pages."""
        connection = await self._active_connection(owner_id)
        found_messages: list[MailMessage] = []
        skipped_count = 0
        seen_tokens: set[str] = set()
        page_token: str | None = None
        while True:
            arguments: dict[str, object] = {
                "query": query,
                "max_results": page_size,
                "verbose": True,
                "include_payload": False,
                "user_id": CURRENT_MAILBOX_USER,
            }
            if page_token:
                arguments["page_token"] = page_token
            fetch_output = await self._provider.execute(
                FETCH_EMAILS_TOOL,
                arguments,
                str(owner_id),
                connection.connected_account_id,
            )
            parsed_messages = [
                gmail_payloads.parse_message(message_data)
                for message_data in gmail_payloads.message_items(fetch_output)
            ]
            page_messages = [message for message in parsed_messages if message is not None]
            found_messages.extend(page_messages)
            skipped_count += len(parsed_messages) - len(page_messages)
            page_token = gmail_payloads.next_page_token(fetch_output)
            if not page_token or page_token in seen_tokens:
                break
            seen_tokens.add(page_token)
        logger.info(
            "gmail_searched",
            owner_id=str(owner_id),
            found=len(found_messages),
            skipped=skipped_count,
            pages=len(seen_tokens) + 1,
        )
        return found_messages

    async def get_message(self, owner_id: UUID, message_id: str) -> MailMessage:
        connection = await self._active_connection(owner_id)
        fetch_output = await self._provider.execute(
            FETCH_MESSAGE_TOOL,
            {
                "message_id": message_id,
                "format": FULL_MESSAGE_FORMAT,
                "user_id": CURRENT_MAILBOX_USER,
            },
            str(owner_id),
            connection.connected_account_id,
        )
        message = gmail_payloads.parse_message(gmail_payloads.single_message(fetch_output))
        if message is None:
            raise GmailProviderError(FETCH_MESSAGE_TOOL, "message payload has no id or date")
        return message

    async def download_attachment(
        self, owner_id: UUID, message_id: str, attachment: MailAttachment
    ) -> bytes:
        connection = await self._active_connection(owner_id)
        attachment_output = await self._provider.execute(
            GET_ATTACHMENT_TOOL,
            {
                "message_id": message_id,
                "attachment_id": attachment.attachment_id,
                "file_name": attachment.filename,
                "user_id": CURRENT_MAILBOX_USER,
            },
            str(owner_id),
            connection.connected_account_id,
        )
        s3url = gmail_payloads.find_s3url(attachment_output)
        if s3url is None:
            raise GmailProviderError(GET_ATTACHMENT_TOOL, "no download url in the tool output")
        return await self._provider.fetch_file(s3url, self._max_attachment_bytes)

    async def parse_webhook(
        self, body: bytes, headers: Mapping[str, str]
    ) -> MailTriggerEvent | None:
        webhook_secret = _secret_text(self._settings)
        if not webhook_secret:
            logger.warning("gmail_webhook_rejected", reason="webhook secret not configured")
            raise WebhookSignatureError
        trigger_event = await self._provider.parse_webhook(body, dict(headers), webhook_secret)
        if trigger_event.get("trigger_slug") != NEW_MESSAGE_TRIGGER:
            logger.info("gmail_webhook_ignored", trigger_slug=trigger_event.get("trigger_slug"))
            return None
        metadata = trigger_event.get("metadata") or {}
        connected_account_id = str((metadata.get("connected_account") or {}).get("id") or "")
        connection = await self._repository.by_account(connected_account_id)
        if connection is None:
            logger.info("gmail_webhook_ignored", reason="unknown connected account")
            return None
        message = gmail_payloads.parse_message(trigger_event.get("payload") or {})
        if message is None:
            logger.warning("gmail_webhook_ignored", reason="message id or date missing")
            return None
        return MailTriggerEvent(
            owner_id=connection.owner_id,
            connected_account_id=connected_account_id,
            message=message,
        )

    async def mcp_session(self, owner_id: UUID) -> McpEndpoint:
        await self._active_connection(owner_id)
        url, headers = await self._provider.read_only_mcp(str(owner_id))
        return McpEndpoint(url=url, headers=headers)

    async def _active_connection(self, owner_id: UUID) -> StoredGmailConnection:
        connection = await self._repository.by_owner(owner_id)
        if connection is None or connection.status != GmailConnectionStatus.ACTIVE:
            raise GmailNotConnectedError
        return connection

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


def _secret_text(settings: ComposioSettings) -> str:
    return settings.webhook_secret.get_secret_value().strip() if settings.webhook_secret else ""
