import json
from collections.abc import Mapping
from uuid import UUID

import httpx
from pydantic import SecretStr

from contracts.whatsapp import WhatsAppDocument, WhatsAppState, WhatsAppUnsupportedMessage
from core.config import KapsoSettings
from core.logging_config import get_logger
from modules.whatsapp_gateway import kapso
from modules.whatsapp_gateway.errors import (
    KapsoMediaError,
    WhatsAppError,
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
PDF_ONLY_REPLY = "Por ahora solo puedo leer boletas en PDF. Envíame la boleta como archivo PDF."


class WhatsAppGatewayService:
    def __init__(
        self,
        repository: WhatsAppPhonesRepository,
        settings: KapsoSettings,
        max_document_bytes: int,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._repository = repository
        self._settings = settings
        self._max_document_bytes = max_document_bytes
        self._transport = transport

    async def register(self, owner_id: UUID, raw_phone: str) -> WhatsAppState:
        phone_e164 = kapso.normalize_user_phone(raw_phone)
        await self._repository.register(owner_id, phone_e164)
        logger.info("whatsapp_phone_registered", owner_id=str(owner_id))
        return self._state(phone_e164)

    async def state(self, owner_id: UUID) -> WhatsAppState:
        return self._state(await self._repository.phone_of(owner_id))

    async def unregister(self, owner_id: UUID) -> WhatsAppState:
        await self._repository.delete(owner_id)
        logger.info("whatsapp_phone_unregistered", owner_id=str(owner_id))
        return self._state(None)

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
        owner_id = await self._linked_owner(unsupported)
        if owner_id is None:
            return
        await self._send_text(unsupported, PDF_ONLY_REPLY)

    async def _linked_owner(
        self, message: WhatsAppDocument | WhatsAppUnsupportedMessage
    ) -> UUID | None:
        sandbox_number_id = self._settings.sandbox_phone_number_id
        is_other_number = bool(sandbox_number_id) and message.phone_number_id != sandbox_number_id
        if is_other_number:
            logger.warning("whatsapp_message_other_number", message_id=message.message_id)
            return None
        owner_id = await self._repository.owner_of(message.sender_phone)
        if owner_id is None:
            logger.info("whatsapp_sender_unknown", message_id=message.message_id)
        return owner_id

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

    def _state(self, phone_e164: str | None) -> WhatsAppState:
        return WhatsAppState(
            phone=phone_e164, sandbox_display_number=self._settings.sandbox_display_number
        )


def _secret_text(secret: SecretStr | None) -> str:
    return secret.get_secret_value().strip() if secret is not None else ""
