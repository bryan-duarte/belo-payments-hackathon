import asyncio
from typing import Any

import httpx
from composio import Composio
from composio.exceptions import (
    ComposioError,
    ComposioMultipleConnectedAccountsError,
    ValidationError,
    WebhookPayloadError,
    WebhookSignatureVerificationError,
)
from composio_client import APIError

from core.config import ComposioSettings
from core.logging_config import get_logger
from modules.mail_gateway.errors import (
    GmailAlreadyConnectedError,
    GmailAttachmentTooLargeError,
    GmailProviderError,
    WebhookSignatureError,
)

logger = get_logger(__name__)

NEW_MESSAGE_TRIGGER = "GMAIL_NEW_GMAIL_MESSAGE"
GMAIL_TOOLKIT = "gmail"
READ_ONLY_TOOLS = ("GMAIL_FETCH_EMAILS", "GMAIL_FETCH_MESSAGE_BY_MESSAGE_ID")
SECURE_SCHEME = "https"
FILE_DOWNLOAD_TIMEOUT_SECONDS = 30
SDK_ERRORS = (ComposioError, APIError, httpx.HTTPError)
WEBHOOK_REJECTION_ERRORS = (
    ValidationError,
    WebhookSignatureVerificationError,
    WebhookPayloadError,
)


class ComposioSdk:
    """The Composio SDK is synchronous, so every call leaves the event loop."""

    def __init__(
        self,
        settings: ComposioSettings,
        http_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._http_transport = http_transport
        self._composio: Composio | None = None

    async def link(self, user_id: str, auth_config_id: str, callback_url: str) -> tuple[str, str]:
        try:
            request = await asyncio.to_thread(
                self._sdk().connected_accounts.link,
                user_id,
                auth_config_id,
                callback_url=callback_url,
            )
        except ComposioMultipleConnectedAccountsError as error:
            raise GmailAlreadyConnectedError from error
        except SDK_ERRORS as error:
            raise GmailProviderError("link") from error
        if not request.redirect_url:
            raise GmailProviderError("link", "no redirect url")
        return request.id, request.redirect_url

    async def account_status(self, connected_account_id: str) -> str:
        try:
            account = await asyncio.to_thread(
                self._sdk().connected_accounts.get, connected_account_id
            )
        except SDK_ERRORS as error:
            raise GmailProviderError("account_status") from error
        return str(account.status)

    async def create_trigger(self, user_id: str, connected_account_id: str, label: str) -> str:
        try:
            trigger = await asyncio.to_thread(
                self._sdk().triggers.create,
                NEW_MESSAGE_TRIGGER,
                user_id=user_id,
                connected_account_id=connected_account_id,
                trigger_config={"labelIds": label},
            )
        except SDK_ERRORS as error:
            raise GmailProviderError("create_trigger") from error
        return trigger.trigger_id

    async def delete_account(self, connected_account_id: str) -> None:
        try:
            await asyncio.to_thread(self._sdk().connected_accounts.delete, connected_account_id)
        except SDK_ERRORS as error:
            raise GmailProviderError("delete_account") from error

    async def execute(
        self, slug: str, arguments: dict[str, Any], user_id: str, connected_account_id: str
    ) -> dict[str, Any]:
        try:
            execution = await asyncio.to_thread(
                self._sdk().tools.execute,
                slug,
                arguments,
                user_id=user_id,
                connected_account_id=connected_account_id,
                version=self._settings.gmail_toolkit_version,
            )
        except SDK_ERRORS as error:
            raise GmailProviderError(slug) from error
        if not execution["successful"]:
            logger.warning("gmail_tool_failed", tool=slug, error=execution.get("error"))
            raise GmailProviderError(slug, execution.get("error"))
        return execution["data"]

    async def fetch_file(self, url: str, max_bytes: int) -> bytes:
        if httpx.URL(url).scheme != SECURE_SCHEME:
            raise GmailProviderError("fetch_file", "attachment url is not https")
        try:
            async with (
                httpx.AsyncClient(
                    timeout=FILE_DOWNLOAD_TIMEOUT_SECONDS, transport=self._http_transport
                ) as http_client,
                http_client.stream("GET", url) as response,
            ):
                response.raise_for_status()
                return await _read_limited(response, max_bytes)
        except httpx.HTTPError as error:
            raise GmailProviderError("fetch_file") from error

    async def parse_webhook(
        self, body: bytes, headers: dict[str, str], secret: str
    ) -> dict[str, Any]:
        try:
            verified_webhook = await asyncio.to_thread(
                self._sdk().triggers.parse, body=body, headers=headers, verify_secret=secret
            )
        except WEBHOOK_REJECTION_ERRORS as error:
            logger.warning("gmail_webhook_rejected", reason=type(error).__name__)
            raise WebhookSignatureError from error
        return dict(verified_webhook.get("payload") or {})

    async def read_only_mcp(self, user_id: str) -> tuple[str, dict[str, str]]:
        try:
            session = await asyncio.to_thread(
                self._sdk().create,
                user_id=user_id,
                toolkits=[GMAIL_TOOLKIT],
                tools={GMAIL_TOOLKIT: {"enable": list(READ_ONLY_TOOLS)}},
                manage_connections=False,
                mcp=True,
            )
        except SDK_ERRORS as error:
            raise GmailProviderError("read_only_mcp") from error
        headers = {name: value for name, value in (session.mcp.headers or {}).items() if value}
        return session.mcp.url, headers

    def _sdk(self) -> Composio:
        if self._composio is not None:
            return self._composio
        if self._settings.api_key is None:
            raise GmailProviderError("configure", "BELO_COMPOSIO__API_KEY is not set")
        try:
            self._composio = Composio(api_key=self._settings.api_key.get_secret_value())
        except ComposioError as error:
            raise GmailProviderError("configure") from error
        return self._composio


async def _read_limited(response: httpx.Response, max_bytes: int) -> bytes:
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content.extend(chunk)
        if len(content) > max_bytes:
            raise GmailAttachmentTooLargeError(max_bytes)
    return bytes(content)
