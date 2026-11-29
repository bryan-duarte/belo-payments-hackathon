from collections.abc import Awaitable, Callable
from typing import Any, Protocol
from uuid import UUID

from modules.demo_mode.mailbox import DEMO_FILE_SCHEME, DemoMailbox, is_demo_account

IsDemoUser = Callable[[UUID], Awaitable[bool]]


class MailProvider(Protocol):
    """The Composio Gmail tools, as the mail gateway calls them."""

    async def link(
        self, user_id: str, auth_config_id: str, callback_url: str
    ) -> tuple[str, str]: ...

    async def account_status(self, connected_account_id: str) -> str: ...

    async def create_trigger(self, user_id: str, connected_account_id: str, label: str) -> str: ...

    async def delete_account(self, connected_account_id: str) -> None: ...

    async def execute(
        self, slug: str, arguments: dict[str, Any], user_id: str, connected_account_id: str
    ) -> dict[str, Any]: ...

    async def fetch_file(self, url: str, max_bytes: int) -> bytes: ...

    async def parse_webhook(
        self, body: bytes, headers: dict[str, str], secret: str
    ) -> dict[str, Any]: ...

    async def read_only_mcp(self, user_id: str) -> tuple[str, dict[str, str]]: ...


class DemoAwareMailProvider:
    """Sends demo accounts to the simulated mailbox and everyone else to the real one.

    A demo account is known by its connected account id (`demo_...`). Only `link` and the MCP
    session, which come before or outside a connection, ask whether the user is a demo user.
    """

    def __init__(self, real: MailProvider, demo: DemoMailbox, is_demo_user: IsDemoUser) -> None:
        self._real = real
        self._demo = demo
        self._is_demo_user = is_demo_user

    async def link(self, user_id: str, auth_config_id: str, callback_url: str) -> tuple[str, str]:
        provider = self._demo if await self._is_demo_user(UUID(user_id)) else self._real
        return await provider.link(user_id, auth_config_id, callback_url)

    async def account_status(self, connected_account_id: str) -> str:
        return await self._by_account(connected_account_id).account_status(connected_account_id)

    async def create_trigger(self, user_id: str, connected_account_id: str, label: str) -> str:
        provider = self._by_account(connected_account_id)
        return await provider.create_trigger(user_id, connected_account_id, label)

    async def delete_account(self, connected_account_id: str) -> None:
        await self._by_account(connected_account_id).delete_account(connected_account_id)

    async def execute(
        self, slug: str, arguments: dict[str, Any], user_id: str, connected_account_id: str
    ) -> dict[str, Any]:
        provider = self._by_account(connected_account_id)
        return await provider.execute(slug, arguments, user_id, connected_account_id)

    async def fetch_file(self, url: str, max_bytes: int) -> bytes:
        provider = self._demo if url.startswith(DEMO_FILE_SCHEME) else self._real
        return await provider.fetch_file(url, max_bytes)

    async def parse_webhook(
        self, body: bytes, headers: dict[str, str], secret: str
    ) -> dict[str, Any]:
        return await self._real.parse_webhook(body, headers, secret)

    async def read_only_mcp(self, user_id: str) -> tuple[str, dict[str, str]]:
        provider = self._demo if await self._is_demo_user(UUID(user_id)) else self._real
        return await provider.read_only_mcp(user_id)

    def _by_account(self, connected_account_id: str) -> MailProvider:
        return self._demo if is_demo_account(connected_account_id) else self._real
