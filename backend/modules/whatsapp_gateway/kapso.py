import hashlib
import hmac
import re
from datetime import UTC, datetime
from pathlib import PurePath
from typing import Any
from urllib.parse import urlsplit

import httpx

from contracts.whatsapp import KapsoSandboxSession, WhatsAppDocument, WhatsAppUnsupportedMessage
from modules.whatsapp_gateway.errors import (
    KapsoMediaError,
    KapsoSandboxError,
    WhatsAppPhoneInvalidError,
)

E164_PHONE = re.compile(r"^\+[1-9]\d{7,14}$")
PHONE_FORMATTING_CHARACTERS = re.compile(r"[\s\-().]")
SHA256_HEX_SIGNATURE = re.compile(r"^[a-f0-9]{64}$", re.IGNORECASE)
DOCUMENT_MESSAGE_TYPE = "document"
PDF_REQUEST_MESSAGE_TYPES = frozenset({"image", "text"})
INBOUND_DIRECTION = "inbound"
PDF_EXTENSION = ".pdf"
PDF_MAGIC = b"%PDF-"
SECURE_SCHEME = "https"
KAPSO_HOST = "kapso.ai"


def normalize_phone(raw_phone: str) -> str:
    compact_phone = PHONE_FORMATTING_CHARACTERS.sub("", raw_phone.strip())
    e164_phone = compact_phone if compact_phone.startswith("+") else f"+{compact_phone}"
    if not E164_PHONE.fullmatch(e164_phone):
        raise WhatsAppPhoneInvalidError(raw_phone)
    return e164_phone


def normalize_user_phone(raw_phone: str) -> str:
    has_country_code = raw_phone.strip().startswith("+")
    if not has_country_code:
        raise WhatsAppPhoneInvalidError(raw_phone)
    return normalize_phone(raw_phone)


def signature_is_valid(secret: str, body: bytes, signature: str | None) -> bool:
    is_well_formed = bool(secret) and bool(signature) and SHA256_HEX_SIGNATURE.fullmatch(signature)
    if not is_well_formed:
        return False
    expected_signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_signature, signature.lower())


def message_payloads(webhook_body: object) -> list[dict[str, Any]]:
    if not isinstance(webhook_body, dict):
        return []
    batched_payloads = webhook_body.get("data")
    if isinstance(batched_payloads, list):
        return [payload for payload in batched_payloads if isinstance(payload, dict)]
    return [webhook_body]


def message_type(payload: dict[str, Any]) -> str | None:
    return _mapping(payload, "message").get("type")


def document_event(payload: dict[str, Any]) -> WhatsAppDocument | None:
    message = _mapping(payload, "message")
    message_metadata = _mapping(message, "kapso")
    conversation = _mapping(payload, "conversation")
    document = _mapping(message, "document")
    media_data = _mapping(message_metadata, "media_data")
    is_inbound_document = (
        message.get("type") == DOCUMENT_MESSAGE_TYPE
        and message_metadata.get("direction") == INBOUND_DIRECTION
    )
    if not is_inbound_document:
        return None
    filename = str(document.get("filename") or media_data.get("filename") or "")
    phone_number_id = _phone_number_id(payload)
    is_pdf = PurePath(filename).suffix.lower() == PDF_EXTENSION
    has_routing_keys = bool(message.get("id")) and bool(phone_number_id)
    if not (is_pdf and has_routing_keys):
        return None
    sender_phone = _sender_phone(conversation)
    if sender_phone is None:
        return None
    return WhatsAppDocument(
        message_id=str(message["id"]),
        phone_number_id=str(phone_number_id),
        sender_phone=sender_phone,
        filename=filename,
        caption=_caption(document, message_metadata),
        media_url=message_metadata.get("media_url") or media_data.get("url"),
        media_id=document.get("id"),
        received_at=_received_at(message.get("timestamp")),
    )


def unsupported_message(payload: dict[str, Any]) -> WhatsAppUnsupportedMessage | None:
    message = _mapping(payload, "message")
    phone_number_id = _phone_number_id(payload)
    is_inbound_image_or_text = (
        message.get("type") in PDF_REQUEST_MESSAGE_TYPES
        and _mapping(message, "kapso").get("direction") == INBOUND_DIRECTION
    )
    has_routing_keys = bool(message.get("id")) and bool(phone_number_id)
    if not (is_inbound_image_or_text and has_routing_keys):
        return None
    sender_phone = _sender_phone(_mapping(payload, "conversation"))
    if sender_phone is None:
        return None
    return WhatsAppUnsupportedMessage(
        message_id=str(message["id"]),
        phone_number_id=str(phone_number_id),
        sender_phone=sender_phone,
    )


def is_kapso_url(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    return host == KAPSO_HOST or host.endswith(f".{KAPSO_HOST}")


async def download_media(
    http_client: httpx.AsyncClient, url: str, headers: dict[str, str], max_bytes: int
) -> bytes:
    if urlsplit(url).scheme != SECURE_SCHEME:
        raise KapsoMediaError("media url is not https")
    content = bytearray()
    try:
        async with http_client.stream("GET", url, headers=headers) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes():
                content.extend(chunk)
                if len(content) > max_bytes:
                    raise KapsoMediaError("media is larger than the limit")
    except httpx.HTTPError as error:
        raise KapsoMediaError("media download failed") from error
    if not content.startswith(PDF_MAGIC):
        raise KapsoMediaError("media is not a pdf")
    return bytes(content)


def _phone_number_id(payload: dict[str, Any]) -> object:
    return payload.get("phone_number_id") or _mapping(payload, "conversation").get(
        "phone_number_id"
    )


def _sender_phone(conversation: dict[str, Any]) -> str | None:
    try:
        return normalize_phone(str(conversation.get("phone_number") or ""))
    except WhatsAppPhoneInvalidError:
        return None


def _caption(document: dict[str, Any], message_metadata: dict[str, Any]) -> str:
    type_data = _mapping(message_metadata, "message_type_data")
    return str(document.get("caption") or type_data.get("caption") or "")


def _received_at(unix_timestamp: object) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(str(unix_timestamp)), tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _mapping(container: dict[str, Any], key: str) -> dict[str, Any]:
    nested_value = container.get(key)
    return nested_value if isinstance(nested_value, dict) else {}


def sandbox_session(body: object) -> KapsoSandboxSession:
    """Read a Kapso sandbox session from a `{"data": {...}}` or bare response."""
    session = body.get("data", body) if isinstance(body, dict) else None
    if not isinstance(session, dict) or not session.get("id"):
        raise KapsoSandboxError("sandbox response has no session")
    return KapsoSandboxSession(
        session_id=str(session["id"]),
        status=str(session.get("status") or ""),
        activation_code=_optional_text(session.get("activation_code")),
        activation_link=_optional_https(session.get("activation_link")),
        expires_at=_timestamp(session.get("expires_at")),
        activated_at=_timestamp(session.get("activated_at")),
    )


def _optional_text(value: object) -> str | None:
    return str(value) if value else None


def _optional_https(value: object) -> str | None:
    return value if isinstance(value, str) and is_secure_url(value) else None


def _timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def is_secure_url(value: object) -> bool:
    return isinstance(value, str) and urlsplit(value).scheme == SECURE_SCHEME
