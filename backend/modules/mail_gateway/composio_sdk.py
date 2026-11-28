import asyncio
from typing import Any

import httpx
from composio import Composio
from composio.exceptions import ComposioError, ComposioMultipleConnectedAccountsError
from composio_client import APIError

from core.config import ComposioSettings
from core.logging_config import get_logger
from modules.mail_gateway.errors import GmailAlreadyConnectedError, GmailProviderError

logger = get_logger(__name__)

NEW_MESSAGE_TRIGGER = "GMAIL_NEW_GMAIL_MESSAGE"
SDK_ERRORS = (ComposioError, APIError, httpx.HTTPError)


class ComposioSdk:
    """The Composio SDK is synchronous, so every call leaves the event loop."""

    def __init__(self, settings: ComposioSettings) -> None:
        self._settings = settings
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
