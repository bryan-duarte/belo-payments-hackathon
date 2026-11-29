from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

REDIRECT_URL = "https://connect.composio.dev/link/abc"


@dataclass
class FakeGmailProvider:
    """Stands in for Composio. Records every call the service makes."""

    account_status_value: str = "ACTIVE"
    email_address: str = "owner@example.com"
    tool_outputs: dict[str, Any] = field(default_factory=dict)
    output_pages: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    links: list[str] = field(default_factory=list)
    triggers: list[str] = field(default_factory=list)
    deleted_accounts: list[str] = field(default_factory=list)
    executions: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    files: dict[str, bytes] = field(default_factory=dict)
    webhook_events: list[dict[str, Any]] = field(default_factory=list)

    async def link(self, user_id: str, auth_config_id: str, callback_url: str) -> tuple[str, str]:
        connected_account_id = f"ca_{uuid4().hex}"
        self.links.append(connected_account_id)
        return connected_account_id, REDIRECT_URL

    async def account_status(self, connected_account_id: str) -> str:
        return self.account_status_value

    async def create_trigger(self, user_id: str, connected_account_id: str, label: str) -> str:
        trigger_id = f"ti_{len(self.triggers) + 1}"
        self.triggers.append(trigger_id)
        return trigger_id

    async def delete_account(self, connected_account_id: str) -> None:
        self.deleted_accounts.append(connected_account_id)

    async def execute(
        self, slug: str, arguments: dict[str, Any], user_id: str, connected_account_id: str
    ) -> dict[str, Any]:
        self.executions.append((slug, arguments))
        if slug == "GMAIL_GET_PROFILE":
            return {"response_data": {"emailAddress": self.email_address}}
        if self.output_pages.get(slug):
            return self.output_pages[slug].pop(0)
        return self.tool_outputs[slug]

    async def fetch_file(self, url: str, max_bytes: int) -> bytes:
        return self.files[url]

    async def parse_webhook(
        self, body: bytes, headers: dict[str, str], secret: str
    ) -> dict[str, Any]:
        return self.webhook_events.pop(0)

    async def read_only_mcp(self, user_id: str) -> tuple[str, dict[str, str]]:
        return f"https://mcp.example/{user_id}", {"x-api-key": "session-key"}
