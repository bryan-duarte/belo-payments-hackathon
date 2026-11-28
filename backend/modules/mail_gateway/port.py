from typing import Any, Protocol


class GmailProvider(Protocol):
    async def link(
        self, user_id: str, auth_config_id: str, callback_url: str
    ) -> tuple[str, str]: ...

    async def account_status(self, connected_account_id: str) -> str: ...

    async def create_trigger(self, user_id: str, connected_account_id: str, label: str) -> str: ...

    async def delete_account(self, connected_account_id: str) -> None: ...

    async def execute(
        self, slug: str, arguments: dict[str, Any], user_id: str, connected_account_id: str
    ) -> dict[str, Any]: ...
