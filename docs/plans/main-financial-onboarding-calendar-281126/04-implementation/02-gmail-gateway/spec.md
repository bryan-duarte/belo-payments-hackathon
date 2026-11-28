# Gmail gateway (Composio)

| | |
|---|---|
| **What changes** | A user connects Gmail through Composio OAuth. The backend can then search mail, read a message, download an attachment, create the new-mail trigger and open a read-only Gmail MCP session for agents. |
| **Who notices** | The user, in the onboarding wizard ("Connect Gmail"). |
| **Files** | 11 new · 4 edited · 0 deleted |
| **Depends on** | [Foundation](../01-foundation/spec.md) |

## Today → Proposed

**Today.** The backend has no mail access. Only Blinka has a Composio integration.

**Proposed.** `GmailClient` wraps the Composio SDK. Each user has one `gmail_connections` row. Confirmation creates a `GMAIL_NEW_GMAIL_MESSAGE` trigger that posts to the webhook of [Bill intake](../08-bill-intake/spec.md).

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/contracts/gmail.py` | `NEW` | `~+70` | `GmailConnectionState`, `GmailConnectStart`, `MailMessage`, `MailAttachment`, `MailTriggerEvent`, `McpEndpoint`. |
| `backend/modules/mail_gateway/models.py` | `NEW` | `~+25` | `GmailConnectionRow`, table `gmail_connections`. |
| `backend/modules/mail_gateway/repository.py` | `NEW` | `~+70` | Upsert, status update, lookup by `connected_account_id`. |
| `backend/modules/mail_gateway/composio_sdk.py` | `NEW` | `+66` | Thin async wrapper over the sync SDK (`asyncio.to_thread`). |
| `backend/modules/mail_gateway/gmail_payloads.py` | `NEW` | `~+60` | Parse `GMAIL_FETCH_EMAILS` / message / trigger payloads into `MailMessage`. Find `s3url`. |
| `backend/modules/mail_gateway/service.py` | `NEW` | `~+150` | Connect, confirm, status, disconnect, search, get, download, parse webhook, MCP session. |
| `backend/modules/mail_gateway/errors.py` | `NEW` | `~+20` | `GmailNotConnectedError`, `GmailProviderError`, `GmailAlreadyConnectedError`, `WebhookSignatureError`. |
| `backend/clients/gmail.py` | `NEW` | `~+45` | `GmailClient` facade. |
| `backend/api/routers/gmail.py` | `NEW` | `~+45` | `POST /gmail/connect`, `POST /gmail/confirm`, `GET /gmail/status`, `DELETE /gmail`. |
| `backend/alembic/versions/product/<rev>_gmail_connections.py` | `NEW` | `~+40` | Create `gmail_connections`. |
| `backend/scripts/bootstrap_composio.py` | `NEW` | `~+35` | Find or create the Gmail auth config. Print its id. |
| `backend/alembic/env.py` | `EDIT` | `~+1 −0` | Add `modules.mail_gateway.models`. |
| `backend/api/routers/__init__.py` | `EDIT` | `~+2 −0` | Add `gmail_router` to `PROTECTED_ROUTERS`. |
| `backend/api/app.py` | `EDIT` | `~+4 −0` | Map the new errors in `DOMAIN_ERROR_RESPONSES`. |
| `backend/container.py` | `EDIT` | `~+6 −0` | Build `GmailClient`. |

## What the user sees

```text
BEFORE                         AFTER (wizard step 2)
┌──────────────────────┐       ┌──────────────────────────────┐
│ (no mail connection) │       │ Belo agent                   │
└──────────────────────┘       │ I read your bank statements  │
                               │ from your mail.              │
                               │ ┌──────────────────────────┐ │
                               │ │ ( Connect Gmail )        │ │
                               │ └──────────────────────────┘ │
                               └──────────────────────────────┘
                               Composio OAuth, then back here
```

## Steps

### Unit 1 — `feat(gmail): store composio gmail connections`

- [ ] **1. Add the table.** Create `GmailConnectionRow`: `owner_id` (pk), `connected_account_id` (unique), `status`, `trigger_id`, `email_address`, `connected_at`, `updated_at`. Write the migration after the current product head.
    - *Done when* `alembic -n product upgrade head` creates `gmail_connections`.
- [ ] **2. Add the repository.** Write `upsert_initiated`, `mark_status`, `set_trigger`, `by_owner`, `by_account`, `delete`.
    - *Done when* the repository round-trips one row.

### Unit 2 — `feat(gmail): connect gmail through composio oauth`

- [ ] **3. Wrap the SDK.** `ComposioSdk` holds one `Composio(api_key=...)`. Every call runs in `asyncio.to_thread`. Each tool call checks `execution["successful"]` and raises `GmailProviderError` on failure.
    - *Done when* `ComposioSdk.link(user_id, auth_config_id, callback_url)` returns a redirect URL.
- [ ] **4. Write connect and confirm.** `start_connect` calls `connected_accounts.link`. `confirm` accepts only an account id stored for the current owner. It reads the status from Composio. If the status is `ACTIVE`, it creates the trigger once.
    - *Done when* a real account reaches `status="active"` with a `trigger_id`.
- [ ] **5. Add the router and the bootstrap script.** Mount `gmail_router` as protected. Port `bootstrap_composio.py` from Blinka.
    - *Done when* `POST /gmail/connect` returns `{redirect_url}` for a signed-in user.

> [!WARNING]
> Never trust the `connected_account_id` from the callback query alone. Check that the id belongs to the current owner. Blinka does the same check.

### Unit 3 — `feat(gmail): read messages and attachments for the backend`

- [ ] **6. Write the payload parsers.** Map `GMAIL_FETCH_EMAILS` items, `GMAIL_FETCH_MESSAGE_BY_MESSAGE_ID` (`format="full"`) and trigger payloads to `MailMessage`. Read `attachmentId`/`attachment_id` and `filename`/`name`.
    - *Done when* a recorded payload from a real statement email parses into a `MailMessage` with one PDF attachment.
- [ ] **7. Write `search`, `get_message` and `download_attachment`.** `download_attachment` calls `GMAIL_GET_ATTACHMENT` and fetches the `s3url` over HTTPS. It refuses files larger than `max_pdf_bytes`.
    - *Done when* `download_attachment` returns PDF bytes that start with `%PDF`.
- [ ] **8. Write `parse_webhook`.** Call `triggers.parse(body, headers, verify_secret)`. Return `None` for an unknown account or a non-message event. Raise `WebhookSignatureError` on a bad signature.
    - *Done when* a replayed signed payload returns a `MailTriggerEvent`.
- [ ] **9. Write `mcp_session`.** Create a Composio session with `toolkits=["gmail"]`. Enable only `GMAIL_FETCH_EMAILS` and `GMAIL_FETCH_MESSAGE_BY_MESSAGE_ID`, with `mcp=True`. Return the URL and the headers.
    - *Done when* `fastmcp.Client(url, headers)` lists only the two read tools.

> [!WARNING]
> Enable only the read tools in the MCP session. A send or delete tool would let an injected email act through the agent.

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/mail_gateway/composio_sdk.py` (new)

```diff
--- /dev/null
+++ b/backend/modules/mail_gateway/composio_sdk.py
@@ -0,0 +1,66 @@
+import asyncio
+from typing import Any
+
+from composio import Composio
+from pydantic import SecretStr
+
+from modules.mail_gateway.errors import GmailProviderError
+
+GMAIL_TOOLKIT = "gmail"
+NEW_MESSAGE_TRIGGER = "GMAIL_NEW_GMAIL_MESSAGE"
+READ_ONLY_TOOLS = ("GMAIL_FETCH_EMAILS", "GMAIL_FETCH_MESSAGE_BY_MESSAGE_ID")
+
+
+class ComposioSdk:
+    """The SDK is synchronous; every call leaves the event loop."""
+
+    def __init__(self, api_key: SecretStr, toolkit_version: str) -> None:
+        self._sdk = Composio(api_key=api_key.get_secret_value())
+        self._version = toolkit_version
+
+    async def link(self, user_id: str, auth_config_id: str, callback_url: str) -> tuple[str, str]:
+        request = await asyncio.to_thread(
+            self._sdk.connected_accounts.link, user_id, auth_config_id, callback_url=callback_url
+        )
+        return request.id, request.redirect_url
+
+    async def account_status(self, connected_account_id: str) -> str:
+        account = await asyncio.to_thread(self._sdk.connected_accounts.get, connected_account_id)
+        return str(account.status)
+
+    async def create_trigger(self, user_id: str, connected_account_id: str, label: str) -> str:
+        trigger = await asyncio.to_thread(
+            self._sdk.triggers.create,
+            NEW_MESSAGE_TRIGGER,
+            user_id=user_id,
+            connected_account_id=connected_account_id,
+            trigger_config={"labelIds": label},
+        )
+        return trigger.trigger_id
+
+    async def execute(
+        self, slug: str, arguments: dict[str, Any], user_id: str, connected_account_id: str
+    ) -> dict[str, Any]:
+        execution = await asyncio.to_thread(
+            self._sdk.tools.execute,
+            slug,
+            arguments,
+            user_id=user_id,
+            connected_account_id=connected_account_id,
+            version=self._version,
+        )
+        if not execution["successful"]:
+            raise GmailProviderError(slug, execution.get("error"))
+        return execution["data"]
+
+    async def parse_webhook(self, body: bytes, headers: dict[str, str], secret: str) -> dict:
+        return await asyncio.to_thread(
+            self._sdk.triggers.parse, body=body, headers=headers, verify_secret=secret
+        )
+
+    async def read_only_mcp(self, user_id: str) -> tuple[str, dict[str, str]]:
+        session = await asyncio.to_thread(
+            self._sdk.create, user_id=user_id, toolkits=[GMAIL_TOOLKIT],
+            tools={GMAIL_TOOLKIT: {"enable": list(READ_ONLY_TOOLS)}}, mcp=True,
+        )
+        return session.mcp.url, dict(session.mcp.headers)
```

> [!WARNING]
> Check the `create` session signature and the `trigger_id` attribute against `composio==0.28.0` before you code. The research read the 0.35 docs. Blinka proved `link`, `get`, `triggers.create`, `tools.execute` and `triggers.parse` on 0.28.

### `backend/modules/mail_gateway/service.py` (new)

```python
class GmailService:
    async def start_connect(self, owner_id: UUID) -> GmailConnectStart: ...
    async def confirm(self, owner_id: UUID, connected_account_id: str) -> GmailConnectionState: ...
    async def status(self, owner_id: UUID) -> GmailConnectionState: ...
    async def disconnect(self, owner_id: UUID) -> None: ...
    async def search(self, owner_id: UUID, query: str, max_results: int = 50) -> list[MailMessage]:
        """GMAIL_FETCH_EMAILS with verbose=True. query uses Gmail syntax:
        'from:(bci.cl) has:attachment filename:pdf newer_than:200d'."""
    async def get_message(self, owner_id: UUID, message_id: str) -> MailMessage: ...
    async def download_attachment(self, owner_id: UUID, message_id: str, attachment: MailAttachment) -> bytes: ...
    async def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> MailTriggerEvent | None: ...
    async def mcp_session(self, owner_id: UUID) -> McpEndpoint: ...
```

## Contracts

```python
# contracts/gmail.py
class GmailConnectionStatus(StrEnum):
    INITIATED = "initiated"; ACTIVE = "active"; FAILED = "failed"; EXPIRED = "expired"; DISCONNECTED = "disconnected"

class GmailConnectionState(ApiModel):
    status: GmailConnectionStatus
    email_address: str | None
    connected_at: datetime | None

class GmailConnectStart(ApiModel):
    redirect_url: str

class GmailConfirmRequest(ApiModel):
    connected_account_id: str = Field(max_length=128)

class MailAttachment(StrictModel):
    attachment_id: str; filename: str; mime_type: str | None

class MailMessage(StrictModel):
    message_id: str; thread_id: str | None
    sender: str; subject: str; body_text: str
    received_at: datetime
    attachments: tuple[MailAttachment, ...]

class MailTriggerEvent(StrictModel):
    owner_id: UUID; connected_account_id: str; message: MailMessage

class McpEndpoint(StrictModel):
    url: str; headers: dict[str, str]
```

## References

| Source | Path | Use it for |
|---|---|---|
| Blinka | `blinka-hackathon/backend/modules/mail_gateway/service.py` | The full Composio flow: `link`, confirm, trigger creation, `tools.execute`, `triggers.parse`, the status refresh. Copy the structure. |
| Blinka | `blinka-hackathon/backend/modules/mail_gateway/gmail.py` | `find_s3url`, the attachment key names, the evidence extension filter. |
| Blinka | `blinka-hackathon/backend/modules/inbox/service.py` | Connection rows, the ownership check on confirm, the 60 s status refresh. |
| Blinka | `blinka-hackathon/backend/scripts/bootstrap_composio.py` | The auth config bootstrap. Port it as is. |
| Blinka | `blinka-hackathon/.agents/skills/composio/` | The Composio skill notes for the SDK. |
| This repo | `backend/modules/belo_gateway/connections.py`, `backend/api/routers/belo.py` | The connection table style and the callback router style of this codebase. |
| Docs | https://docs.composio.dev/toolkits/gmail.md, https://docs.composio.dev/docs/sessions-via-mcp.md | The tool slugs, the arguments and the MCP session. |
