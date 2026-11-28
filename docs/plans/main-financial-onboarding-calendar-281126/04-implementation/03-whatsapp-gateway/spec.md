# WhatsApp gateway (Kapso sandbox)

| | |
|---|---|
| **What changes** | A user registers a phone number. Documents that the user sends to the Kapso sandbox number reach the backend as signed webhooks. |
| **Who notices** | The user, who can forward a bill PDF on WhatsApp. |
| **Files** | 9 new · 3 edited · 0 deleted |
| **Depends on** | [Foundation](../01-foundation/spec.md) |

## Today → Proposed

**Today.** The backend has no WhatsApp channel.

**Proposed.** `WhatsAppClient` stores one phone per user. It verifies Kapso webhooks with HMAC-SHA256. It downloads document media and hands each document to [Bill intake](../08-bill-intake/spec.md).

> [!DECISION]
> Port only the Blinka sandbox mode. The user registers a phone, and the backend routes by the sender phone. The "own number" mode with Kapso customers and setup links is out of scope.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/contracts/whatsapp.py` | `NEW` | `~+40` | `WhatsAppRegistration`, `WhatsAppState`, `WhatsAppDocument`. |
| `backend/modules/whatsapp_gateway/models.py` | `NEW` | `~+20` | `WhatsAppPhoneRow`, table `whatsapp_phones` (unique phone). |
| `backend/modules/whatsapp_gateway/repository.py` | `NEW` | `~+50` | Register, lookup by phone, delete. |
| `backend/modules/whatsapp_gateway/kapso.py` | `NEW` | `+44` | Signature check, `document_event` parse, media download. |
| `backend/modules/whatsapp_gateway/service.py` | `NEW` | `~+70` | `register`, `state`, `unregister`, `parse_webhook`, `download_document`. |
| `backend/modules/whatsapp_gateway/errors.py` | `NEW` | `~+12` | `WhatsAppPhoneTakenError`, `KapsoMediaError`. |
| `backend/clients/whatsapp.py` | `NEW` | `~+30` | `WhatsAppClient` facade. |
| `backend/alembic/versions/product/<rev>_whatsapp_phones.py` | `NEW` | `~+30` | Create `whatsapp_phones`. |
| `backend/api/routers/whatsapp.py` | `NEW` | `~+35` | `PUT /whatsapp/phone`, `GET /whatsapp`, `DELETE /whatsapp/phone`. |
| `backend/alembic/env.py` | `EDIT` | `~+1 −0` | Add `modules.whatsapp_gateway.models`. |
| `backend/api/routers/__init__.py` | `EDIT` | `~+2 −0` | Mount `whatsapp_router` as protected. |
| `backend/container.py` | `EDIT` | `~+5 −0` | Build `WhatsAppClient`. |

## Steps

### Unit 1 — `feat(whatsapp): register a phone for the kapso sandbox`

- [ ] **1. Add the table and the repository.** `whatsapp_phones`: `owner_id` (pk), `phone_e164` (unique), `created_at`.
    - *Done when* a second owner cannot register the same phone (409).
- [ ] **2. Add the router.** `PUT /whatsapp/phone {phone}` normalizes the phone to E.164. `GET /whatsapp` returns the phone and the sandbox display number.
    - *Done when* the response shows `sandbox_display_number` from the settings.

### Unit 2 — `feat(whatsapp): receive kapso document webhooks`

- [ ] **3. Port the Kapso helpers.** Port the HMAC check, the `document_event` parse and the media download from Blinka. Accept HTTPS media only, up to `max_pdf_bytes`.
    - *Done when* a recorded Kapso payload with a valid signature returns a `WhatsAppDocument`.
- [ ] **4. Write `parse_webhook`.** Return `None` for an unknown sender or a message that is not a document.
    - *Done when* a text message returns `None` and no error.

> [!WARNING]
> Compare the signatures with `hmac.compare_digest`. Never use `==` on a secret.

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/whatsapp_gateway/kapso.py` (new)

```diff
--- /dev/null
+++ b/backend/modules/whatsapp_gateway/kapso.py
@@ -0,0 +1,44 @@
+import hashlib
+import hmac
+from typing import Any
+
+import httpx
+
+from contracts.whatsapp import WhatsAppDocument
+from modules.whatsapp_gateway.errors import KapsoMediaError
+
+SIGNATURE_HEADER = "x-webhook-signature"
+
+
+def signature_is_valid(secret: str, body: bytes, signature: str | None) -> bool:
+    if not secret or not signature:
+        return False
+    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
+    return hmac.compare_digest(expected, signature.lower())
+
+
+def document_event(payload: dict[str, Any]) -> WhatsAppDocument | None:
+    message = payload.get("message") or {}
+    if message.get("direction") != "inbound" or message.get("type") != "document":
+        return None
+    document = message.get("document") or {}
+    return WhatsAppDocument(
+        message_id=str(message["id"]),
+        sender_phone=str(message["from"]),
+        filename=document.get("filename") or "document.pdf",
+        media_url=document.get("media_url"),
+        media_id=document.get("id"),
+        caption=document.get("caption") or "",
+    )
+
+
+async def download_media(
+    client: httpx.AsyncClient, url: str, max_bytes: int
+) -> bytes:
+    if not url.startswith("https://"):
+        raise KapsoMediaError("media url is not https")
+    response = await client.get(url, timeout=30)
+    response.raise_for_status()
+    if len(response.content) > max_bytes:
+        raise KapsoMediaError("media larger than the limit")
+    return response.content
```

> [!WARNING]
> Copy the exact payload keys from the Blinka `kapso.py`. The keys above are a sketch. Blinka holds the keys of the v2 payload that it tested.

## Contracts

```python
# contracts/whatsapp.py
class WhatsAppRegistration(ApiModel):
    phone: str = Field(min_length=8, max_length=20)

class WhatsAppState(ApiModel):
    phone: str | None
    sandbox_display_number: str

class WhatsAppDocument(StrictModel):
    message_id: str; sender_phone: str; filename: str
    media_url: str | None; media_id: str | None; caption: str

# clients/whatsapp.py
async def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> tuple[UUID, WhatsAppDocument] | None
async def download_document(self, document: WhatsAppDocument) -> bytes
```

## References

| Source | Path | Use it for |
|---|---|---|
| Blinka | `blinka-hackathon/backend/modules/whatsapp_gateway/kapso.py` | The HMAC check, `document_event`, the media URL and media id resolution. Port it. |
| Blinka | `blinka-hackathon/backend/modules/whatsapp_gateway/service.py` | Sandbox routing by the sender phone. |
| Blinka | `blinka-hackathon/backend/scripts/bootstrap_kapso.py` | The webhook registration on the sandbox number. |
| Blinka | `blinka-hackathon/.agents/skills/integrate-whatsapp/` | The Kapso API notes. |
| Blinka | `blinka-hackathon/frontend/src/components/inbox/WhatsAppCard.tsx` | The phone registration card for [Onboarding UI](../11-onboarding-ui/spec.md). |
