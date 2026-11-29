import json
import re
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime
from uuid import UUID

import httpx
from pydantic import SecretStr

from contracts.whatsapp import (
    KapsoPhoneNumber,
    KapsoSandboxSession,
    KapsoSetupLink,
    WhatsAppActivation,
    WhatsAppDocument,
    WhatsAppLinkStatus,
    WhatsAppPhoneRecord,
    WhatsAppSetupStart,
    WhatsAppState,
    WhatsAppUnsupportedMessage,
)
from core.config import KapsoSettings
from core.logging_config import get_logger
from modules.whatsapp_gateway import kapso
from modules.whatsapp_gateway.errors import (
    KapsoMediaError,
    KapsoPlatformError,
    KapsoSandboxError,
    WhatsAppBusinessUnavailableError,
    WhatsAppError,
    WhatsAppNotRegisteredError,
    WhatsAppSetupMismatchError,
    WhatsAppSignatureError,
)
from modules.whatsapp_gateway.repository import WhatsAppPhonesRepository

logger = get_logger(__name__)

KAPSO_META_PATH = "/meta/whatsapp/v24.0"
API_KEY_HEADER = "X-API-Key"
WEBHOOK_EVENT_HEADER = "x-webhook-event"
WEBHOOK_SIGNATURE_HEADER = "x-webhook-signature"
MESSAGE_RECEIVED_EVENT = "whatsapp.message.received"
RESPONSE_DATA_KEY = "data"
DOWNLOAD_URL_KEY = "download_url"
REQUEST_TIMEOUT_SECONDS = 30
DEMO_MEDIA_SCHEME = "demo://"
PDF_ONLY_REPLY = "Por ahora solo puedo leer boletas en PDF. Envíame la boleta como archivo PDF."
SANDBOX_SESSIONS_PATH = "/sandbox_sessions"
SANDBOX_SESSION_KEY = "whatsapp_sandbox_session"
KAPSO_ACTIVE_STATUS = "active"
WA_ME_URL = "https://wa.me/"
NON_DIGITS = re.compile(r"\D")
KAPSO_PLATFORM_PATH = "/platform/v1"
SETUP_LINK_CONNECTION_TYPES = ["coexistence", "dedicated"]
SETUP_LINK_LANGUAGE = "es"
KAPSO_WEBHOOK_KIND = "kapso"
WEBHOOK_PAYLOAD_VERSION = "v2"
BUSINESS_CALLBACK_PATH = "/connect/whatsapp/callback"


class WhatsAppGatewayService:
    def __init__(
        self,
        repository: WhatsAppPhonesRepository,
        settings: KapsoSettings,
        max_document_bytes: int,
        transport: httpx.AsyncBaseTransport | None = None,
        console_url: str = "",
        is_demo_user: Callable[[UUID], Awaitable[bool]] | None = None,
        demo_document: Callable[[str], bytes] | None = None,
    ) -> None:
        """`is_demo_user` and `demo_document` let demo accounts skip Kapso entirely."""
        self._is_demo_user = is_demo_user
        self._demo_document = demo_document
        self._repository = repository
        self._settings = settings
        self._max_document_bytes = max_document_bytes
        self._transport = transport
        self._console_url = console_url

    async def register(self, owner_id: UUID, raw_phone: str) -> WhatsAppState:
        """Save the phone and ask Kapso for an activation code for it.

        Saving the same phone again keeps an active link or a code that is still valid.
        """
        phone_e164 = kapso.normalize_user_phone(raw_phone)
        current = await self._repository.get(owner_id)
        if current is not None and current.phone_e164 == phone_e164 and _is_still_usable(current):
            return await self.state(owner_id)
        await self._repository.register(owner_id, phone_e164)
        logger.info("whatsapp_phone_registered", owner_id=str(owner_id))
        if self._is_demo_user is not None and await self._is_demo_user(owner_id):
            await self._repository.mark_active(owner_id)
            logger.info("whatsapp_phone_activated", owner_id=str(owner_id), via="demo")
            return await self.state(owner_id)
        await self._start_activation(owner_id, phone_e164)
        return await self.state(owner_id)

    async def new_activation(self, owner_id: UUID) -> WhatsAppState:
        current = await self._repository.get(owner_id)
        if current is None:
            raise WhatsAppNotRegisteredError
        if current.status is WhatsAppLinkStatus.PENDING:
            await self._start_activation(owner_id, current.phone_e164)
        return await self.state(owner_id)

    async def state(self, owner_id: UUID) -> WhatsAppState:
        current = await self._repository.get(owner_id)
        if current is None:
            return self._state(None)
        if current.status is WhatsAppLinkStatus.PENDING and current.kapso_session_id:
            current = await self._refresh_session(owner_id, current)
        return self._state(current)

    async def unregister(self, owner_id: UUID) -> WhatsAppState:
        await self._repository.delete(owner_id)
        logger.info("whatsapp_phone_unregistered", owner_id=str(owner_id))
        return self._state(None)

    async def start_business_connection(self, owner_id: UUID, label: str) -> WhatsAppSetupStart:
        """Start blinka's own-number path: a Kapso setup link that runs the Meta signup."""
        if not self._business_available():
            raise WhatsAppBusinessUnavailableError
        setup = await self._repository.business_setup(owner_id)
        customer_id = (
            setup.kapso_customer_id if setup else await self._ensure_customer(owner_id, label)
        )
        setup_link = await self._create_setup_link(customer_id)
        await self._repository.save_business_setup(owner_id, customer_id, setup_link.setup_link_id)
        logger.info("whatsapp_business_setup_started", owner_id=str(owner_id))
        return WhatsAppSetupStart(redirect_url=setup_link.url)

    async def confirm_business_number(
        self, owner_id: UUID, setup_link_id: str, phone_number_id: str
    ) -> WhatsAppState:
        """Check the Kapso redirect against Kapso itself, then link the number."""
        current = await self._repository.get(owner_id)
        is_already_linked = (
            current is not None
            and current.phone_number_id == phone_number_id
            and current.status is WhatsAppLinkStatus.ACTIVE
        )
        if is_already_linked:
            return await self.state(owner_id)
        setup = await self._repository.business_setup(owner_id)
        if setup is None or setup.setup_link_id != setup_link_id:
            raise WhatsAppSetupMismatchError
        number = await self._owned_number(setup.kapso_customer_id, phone_number_id)
        phone_e164 = kapso.normalize_phone(number.display_phone_number or "")
        webhook_id = await self._ensure_message_webhook(phone_number_id)
        await self._repository.activate_business_number(
            owner_id, phone_e164, phone_number_id, webhook_id
        )
        await self._repository.save_business_setup(owner_id, setup.kapso_customer_id, None)
        logger.info("whatsapp_business_number_linked", owner_id=str(owner_id))
        return await self.state(owner_id)

    def _business_available(self) -> bool:
        return bool(self._settings.webhook_url) and bool(_secret_text(self._settings.api_key))

    async def _ensure_customer(self, owner_id: UUID, label: str) -> str:
        customer = await self._platform_request(
            "POST",
            "/customers",
            json_body={"customer": {"name": label, "external_customer_id": str(owner_id)}},
        )
        if not isinstance(customer, dict) or not customer.get("id"):
            raise KapsoPlatformError("customer response has no id")
        return str(customer["id"])

    async def _create_setup_link(self, customer_id: str) -> KapsoSetupLink:
        callback_url = self._settings.callback_url or (
            f"{self._console_url.rstrip('/')}{BUSINESS_CALLBACK_PATH}"
        )
        setup_link = await self._platform_request(
            "POST",
            f"/customers/{customer_id}/setup_links",
            json_body={
                "setup_link": {
                    "success_redirect_url": callback_url,
                    "failure_redirect_url": callback_url,
                    "allowed_connection_types": SETUP_LINK_CONNECTION_TYPES,
                    "language": SETUP_LINK_LANGUAGE,
                }
            },
        )
        is_valid_link = (
            isinstance(setup_link, dict)
            and setup_link.get("id")
            and kapso.is_secure_url(setup_link.get("url"))
        )
        if not is_valid_link:
            raise KapsoPlatformError("setup link response has no https url")
        return KapsoSetupLink(setup_link_id=str(setup_link["id"]), url=str(setup_link["url"]))

    async def _owned_number(self, customer_id: str, phone_number_id: str) -> KapsoPhoneNumber:
        numbers = await self._platform_request(
            "GET",
            "/whatsapp/phone_numbers",
            params={"customer_id": customer_id, "phone_number_id": phone_number_id},
        )
        for number in numbers if isinstance(numbers, list) else []:
            is_owned = (
                isinstance(number, dict)
                and str(number.get("phone_number_id")) == phone_number_id
                and str(number.get("customer_id")) == customer_id
            )
            if is_owned:
                return KapsoPhoneNumber(
                    phone_number_id=phone_number_id,
                    customer_id=customer_id,
                    display_phone_number=number.get("display_phone_number"),
                )
        raise WhatsAppSetupMismatchError

    async def _ensure_message_webhook(self, phone_number_id: str) -> str | None:
        path = f"/whatsapp/phone_numbers/{phone_number_id}/webhooks"
        existing = await self._platform_request("GET", path)
        registered_urls = {
            webhook.get("url")
            for webhook in (existing if isinstance(existing, list) else [])
            if isinstance(webhook, dict)
        }
        if self._settings.webhook_url in registered_urls:
            return None
        webhook = await self._platform_request(
            "POST",
            path,
            json_body={
                "whatsapp_webhook": {
                    "url": self._settings.webhook_url,
                    "secret_key": _secret_text(self._settings.webhook_secret),
                    "events": [MESSAGE_RECEIVED_EVENT],
                    "kind": KAPSO_WEBHOOK_KIND,
                    "payload_version": WEBHOOK_PAYLOAD_VERSION,
                    "active": True,
                    "buffer_enabled": False,
                }
            },
        )
        return str(webhook["id"]) if isinstance(webhook, dict) and webhook.get("id") else None

    async def _platform_request(
        self,
        method: str,
        path: str,
        json_body: dict[str, object] | None = None,
        params: dict[str, str] | None = None,
    ) -> object:
        api_key = _secret_text(self._settings.api_key)
        if not api_key:
            raise WhatsAppBusinessUnavailableError
        try:
            async with self._http_client() as http_client:
                response = await http_client.request(
                    method,
                    f"{self._settings.base_url.rstrip('/')}{KAPSO_PLATFORM_PATH}{path}",
                    json=json_body,
                    params=params,
                    headers={API_KEY_HEADER: api_key},
                )
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as error:
            logger.warning("kapso_platform_request_failed", method=method, path=path)
            raise KapsoPlatformError("platform request failed") from error
        if isinstance(body, dict) and RESPONSE_DATA_KEY in body:
            return body[RESPONSE_DATA_KEY]
        return body

    async def _start_activation(self, owner_id: UUID, phone_e164: str) -> None:
        """Create a Kapso sandbox session. Without one, the first message activates the phone."""
        try:
            sandbox = await self._sandbox_request(
                "POST", SANDBOX_SESSIONS_PATH, json_body=self._session_body(phone_e164)
            )
        except KapsoSandboxError:
            logger.warning("whatsapp_activation_unavailable", owner_id=str(owner_id))
            return
        await self._repository.save_session(owner_id, sandbox)
        if sandbox.status == KAPSO_ACTIVE_STATUS:
            await self._repository.mark_active(owner_id, sandbox.activated_at)
        logger.info("whatsapp_activation_started", owner_id=str(owner_id))

    async def _refresh_session(
        self, owner_id: UUID, current: WhatsAppPhoneRecord
    ) -> WhatsAppPhoneRecord:
        try:
            sandbox = await self._sandbox_request(
                "GET", f"{SANDBOX_SESSIONS_PATH}/{current.kapso_session_id}"
            )
        except KapsoSandboxError:
            return current
        if sandbox.status != KAPSO_ACTIVE_STATUS:
            return current
        await self._repository.mark_active(owner_id, sandbox.activated_at)
        logger.info("whatsapp_phone_activated", owner_id=str(owner_id), via="kapso_session")
        return await self._repository.get(owner_id) or current

    def _session_body(self, phone_e164: str) -> dict[str, object]:
        session: dict[str, object] = {"phone_number": phone_e164}
        if self._settings.sandbox_agent_id:
            session["agent_id"] = self._settings.sandbox_agent_id
        return {SANDBOX_SESSION_KEY: session}

    async def _sandbox_request(
        self, method: str, path: str, json_body: dict[str, object] | None = None
    ) -> KapsoSandboxSession:
        api_key = _secret_text(self._settings.api_key)
        if not api_key:
            raise KapsoSandboxError("kapso api key is not configured")
        try:
            async with self._http_client() as http_client:
                response = await http_client.request(
                    method,
                    f"{self._settings.sandbox_api_url.rstrip('/')}{path}",
                    json=json_body,
                    headers={API_KEY_HEADER: api_key},
                )
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as error:
            logger.warning("kapso_sandbox_request_failed", method=method, path=path)
            raise KapsoSandboxError("sandbox request failed") from error
        return kapso.sandbox_session(body)

    async def parse_webhook(
        self, body: bytes, headers: Mapping[str, str]
    ) -> list[tuple[UUID, WhatsAppDocument]]:
        secret = _secret_text(self._settings.webhook_secret)
        if not kapso.signature_is_valid(secret, body, headers.get(WEBHOOK_SIGNATURE_HEADER)):
            raise WhatsAppSignatureError
        if headers.get(WEBHOOK_EVENT_HEADER) != MESSAGE_RECEIVED_EVENT:
            return []
        try:
            webhook_body = json.loads(body)
        except json.JSONDecodeError:
            logger.warning("whatsapp_webhook_malformed")
            return []
        routed_documents = []
        for payload in kapso.message_payloads(webhook_body):
            routed_document = await self._route(payload)
            if routed_document is not None:
                routed_documents.append(routed_document)
        return routed_documents

    async def download_document(self, document: WhatsAppDocument) -> bytes:
        media_url = document.media_url or ""
        if self._demo_document is not None and media_url.startswith(DEMO_MEDIA_SCHEME):
            return self._demo_document(media_url.removeprefix(DEMO_MEDIA_SCHEME))
        async with self._http_client() as http_client:
            if document.media_id is not None:
                download_url = await self._media_download_url(http_client, document)
                return await kapso.download_media(
                    http_client, download_url, {}, self._max_document_bytes
                )
            if document.media_url is not None:
                headers = self._auth_headers() if kapso.is_kapso_url(document.media_url) else {}
                return await kapso.download_media(
                    http_client, document.media_url, headers, self._max_document_bytes
                )
        raise KapsoMediaError("document has no media reference")

    async def _route(self, payload: dict) -> tuple[UUID, WhatsAppDocument] | None:
        document = kapso.document_event(payload)
        if document is None:
            await self._ask_for_pdf(payload)
            return None
        owner_id = await self._linked_owner(document)
        if owner_id is None:
            return None
        return owner_id, document

    async def _ask_for_pdf(self, payload: dict) -> None:
        unsupported = kapso.unsupported_message(payload)
        if unsupported is None:
            logger.debug("whatsapp_message_ignored", message_type=kapso.message_type(payload))
            return
        if not self._is_sandbox_message(unsupported):
            # Never answer from someone's own business number to their contacts.
            return
        owner_id = await self._linked_owner(unsupported)
        if owner_id is None:
            return
        await self._send_text(unsupported, PDF_ONLY_REPLY)

    async def _linked_owner(
        self, message: WhatsAppDocument | WhatsAppUnsupportedMessage
    ) -> UUID | None:
        if not self._is_sandbox_message(message):
            business_owner_id = await self._repository.owner_of_number(message.phone_number_id)
            if business_owner_id is None:
                logger.warning("whatsapp_message_other_number", message_id=message.message_id)
            return business_owner_id
        owner_id = await self._repository.owner_of(message.sender_phone)
        if owner_id is None:
            logger.info("whatsapp_sender_unknown", message_id=message.message_id)
            return None
        await self._activate_on_first_message(owner_id)
        return owner_id

    def _is_sandbox_message(self, message: WhatsAppDocument | WhatsAppUnsupportedMessage) -> bool:
        sandbox_number_id = self._settings.sandbox_phone_number_id
        return not sandbox_number_id or message.phone_number_id == sandbox_number_id

    async def _activate_on_first_message(self, owner_id: UUID) -> None:
        current = await self._repository.get(owner_id)
        if current is not None and current.status is WhatsAppLinkStatus.PENDING:
            await self._repository.mark_active(owner_id)
            logger.info("whatsapp_phone_activated", owner_id=str(owner_id), via="first_message")

    async def _send_text(self, recipient: WhatsAppUnsupportedMessage, text: str) -> None:
        try:
            async with self._http_client() as http_client:
                response = await http_client.post(
                    f"{self._settings.base_url}{KAPSO_META_PATH}/"
                    f"{recipient.phone_number_id}/messages",
                    json={
                        "messaging_product": "whatsapp",
                        "recipient_type": "individual",
                        "to": recipient.sender_phone.removeprefix("+"),
                        "type": "text",
                        "text": {"body": text},
                    },
                    headers=self._auth_headers(),
                )
                response.raise_for_status()
        except (httpx.HTTPError, WhatsAppError):
            logger.warning("whatsapp_reply_failed", message_id=recipient.message_id, exc_info=True)
            return
        logger.info("whatsapp_reply_sent", message_id=recipient.message_id)

    async def _media_download_url(
        self, http_client: httpx.AsyncClient, document: WhatsAppDocument
    ) -> str:
        try:
            response = await http_client.get(
                f"{self._settings.base_url}{KAPSO_META_PATH}/{document.media_id}",
                params={"phone_number_id": document.phone_number_id},
                headers=self._auth_headers(),
            )
            response.raise_for_status()
            media = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise KapsoMediaError("media lookup failed") from error
        if isinstance(media, dict) and isinstance(media.get(RESPONSE_DATA_KEY), dict):
            media = media[RESPONSE_DATA_KEY]
        download_url = media.get(DOWNLOAD_URL_KEY) if isinstance(media, dict) else None
        if not isinstance(download_url, str):
            raise KapsoMediaError("media lookup returned no download url")
        return download_url

    def _auth_headers(self) -> dict[str, str]:
        api_key = _secret_text(self._settings.api_key)
        if not api_key:
            raise KapsoMediaError("kapso api key is not configured")
        return {API_KEY_HEADER: api_key}

    def _http_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=False, transport=self._transport
        )

    def _state(self, current: WhatsAppPhoneRecord | None) -> WhatsAppState:
        display_number = self._settings.sandbox_display_number
        chat_link = _wa_me_link(display_number) if display_number else None
        if current is None:
            return WhatsAppState(
                phone=None,
                sandbox_display_number=display_number,
                chat_link=chat_link,
                own_number_available=self._business_available(),
            )
        activation = None
        if current.status is WhatsAppLinkStatus.PENDING and current.activation_code:
            activation = WhatsAppActivation(
                code=current.activation_code,
                link=current.activation_link,
                expires_at=current.activation_expires_at,
            )
        return WhatsAppState(
            phone=current.phone_e164,
            status=current.status,
            mode=current.mode,
            activation=activation,
            activated_at=current.activated_at,
            sandbox_display_number=display_number,
            chat_link=chat_link,
            own_number_available=self._business_available(),
        )


def _is_still_usable(current: WhatsAppPhoneRecord) -> bool:
    if current.status is WhatsAppLinkStatus.ACTIVE:
        return True
    expires_at = current.activation_expires_at
    return expires_at is not None and expires_at > datetime.now(UTC)


def _wa_me_link(phone: str) -> str:
    return f"{WA_ME_URL}{NON_DIGITS.sub('', phone)}"


def _secret_text(secret: SecretStr | None) -> str:
    return secret.get_secret_value().strip() if secret is not None else ""
