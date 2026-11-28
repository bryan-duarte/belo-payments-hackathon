import hashlib
import hmac
import json
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr

from contracts.whatsapp import WhatsAppDocument
from core.config import KapsoSettings
from core.db import Pools
from modules.whatsapp_gateway import (
    KapsoMediaError,
    WhatsAppGatewayService,
    WhatsAppPhonesRepository,
    WhatsAppSignatureError,
)

WEBHOOK_SECRET = "test-webhook-secret"
SANDBOX_NUMBER_ID = "sandbox-number-1"
MEDIA_ID = "media-123"
DOWNLOAD_URL = "https://files.kapso.test/bill.pdf"
PDF_BYTES = b"%PDF-1.7\n bill"
MAX_DOCUMENT_BYTES = 1024
RECEIVED_EVENT = "whatsapp.message.received"


def _fresh_phone() -> str:
    return f"+569{uuid4().int % 10**8:08d}"


def _document_payload(sender_phone: str) -> dict:
    return {
        "message": {
            "id": f"wamid.{uuid4().hex}",
            "timestamp": "1730093000",
            "type": "document",
            "document": {"id": MEDIA_ID, "filename": "Cuenta luz.pdf", "caption": "luz nov"},
            "kapso": {
                "direction": "inbound",
                "status": "received",
                "has_media": True,
                "media_url": "https://api.kapso.ai/media/abc",
                "media_data": {
                    "url": "https://api.kapso.ai/media/abc",
                    "filename": "Cuenta luz.pdf",
                    "content_type": "application/pdf",
                    "byte_size": 14,
                },
            },
        },
        "conversation": {
            "id": "conv_123",
            "phone_number": sender_phone.removeprefix("+"),
            "phone_number_id": SANDBOX_NUMBER_ID,
        },
        "phone_number_id": SANDBOX_NUMBER_ID,
    }


def _text_payload(sender_phone: str) -> dict:
    payload = _document_payload(sender_phone)
    payload["message"] = {
        "id": "wamid.text",
        "type": "text",
        "text": {"body": "hola"},
        "kapso": {"direction": "inbound"},
    }
    return payload


def _signed(payload: dict) -> tuple[bytes, dict[str, str]]:
    body = json.dumps(payload).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return body, {"x-webhook-signature": signature, "x-webhook-event": RECEIVED_EVENT}


def _media_server(request: httpx.Request, media: bytes = PDF_BYTES) -> httpx.Response:
    if request.url.path.endswith(f"/meta/whatsapp/v24.0/{MEDIA_ID}"):
        assert request.headers["X-API-Key"] == "test-api-key"
        return httpx.Response(200, json={"download_url": DOWNLOAD_URL})
    if str(request.url) == DOWNLOAD_URL:
        assert "X-API-Key" not in request.headers
        return httpx.Response(200, content=media)
    return httpx.Response(404)


def _service(
    pools: Pools, transport: httpx.AsyncBaseTransport | None = None
) -> WhatsAppGatewayService:
    return WhatsAppGatewayService(
        WhatsAppPhonesRepository(pools.product.sessionmaker),
        KapsoSettings(
            api_key=SecretStr("test-api-key"),
            webhook_secret=SecretStr(WEBHOOK_SECRET),
            sandbox_phone_number_id=SANDBOX_NUMBER_ID,
        ),
        MAX_DOCUMENT_BYTES,
        transport,
    )


async def _registered_owner(whatsapp: WhatsAppGatewayService) -> tuple[UUID, str]:
    owner_id, phone = uuid4(), _fresh_phone()
    await whatsapp.register(owner_id, phone)
    return owner_id, phone


async def test_signed_document_routes_to_the_registered_owner(pools: Pools) -> None:
    whatsapp = _service(pools)
    owner_id, phone = await _registered_owner(whatsapp)

    routed = await whatsapp.parse_webhook(*_signed(_document_payload(phone)))

    assert len(routed) == 1
    routed_owner_id, document = routed[0]
    assert routed_owner_id == owner_id
    assert document.sender_phone == phone
    assert document.filename == "Cuenta luz.pdf"
    assert document.caption == "luz nov"
    assert document.media_id == MEDIA_ID


async def test_batched_delivery_returns_each_document(pools: Pools) -> None:
    whatsapp = _service(pools)
    _, phone = await _registered_owner(whatsapp)
    batch = {"data": [_document_payload(phone), _text_payload(phone), _document_payload(phone)]}

    routed = await whatsapp.parse_webhook(*_signed(batch))

    assert len(routed) == 2


async def test_bad_signature_raises(pools: Pools) -> None:
    whatsapp = _service(pools)
    body, headers = _signed(_document_payload(_fresh_phone()))
    tampered_headers = {**headers, "x-webhook-signature": "0" * 64}

    with pytest.raises(WhatsAppSignatureError):
        await whatsapp.parse_webhook(body, tampered_headers)
    with pytest.raises(WhatsAppSignatureError):
        await whatsapp.parse_webhook(body, {"x-webhook-event": RECEIVED_EVENT})


@pytest.mark.parametrize("is_sender_registered", [True, False])
async def test_text_message_or_unknown_sender_returns_nothing(
    pools: Pools, is_sender_registered: bool
) -> None:
    whatsapp = _service(pools)
    _, phone = await _registered_owner(whatsapp)
    payload = _text_payload(phone) if is_sender_registered else _document_payload(_fresh_phone())

    assert await whatsapp.parse_webhook(*_signed(payload)) == []


async def test_other_number_and_non_pdf_documents_are_ignored(pools: Pools) -> None:
    whatsapp = _service(pools)
    _, phone = await _registered_owner(whatsapp)
    other_number = _document_payload(phone)
    other_number["phone_number_id"] = "someone-else"
    spreadsheet = _document_payload(phone)
    spreadsheet["message"]["document"]["filename"] = "gastos.xlsx"

    assert await whatsapp.parse_webhook(*_signed(other_number)) == []
    assert await whatsapp.parse_webhook(*_signed(spreadsheet)) == []


async def test_download_resolves_the_media_id(pools: Pools) -> None:
    whatsapp = _service(pools, httpx.MockTransport(_media_server))
    _, phone = await _registered_owner(whatsapp)
    [(_, document)] = await whatsapp.parse_webhook(*_signed(_document_payload(phone)))

    assert await whatsapp.download_document(document) == PDF_BYTES


@pytest.mark.parametrize(
    ("media", "media_url"),
    [
        (b"%PDF-" + b"x" * MAX_DOCUMENT_BYTES, "https://api.kapso.ai/media/abc"),
        (b"<html>not a pdf</html>", "https://api.kapso.ai/media/abc"),
        (PDF_BYTES, "http://api.kapso.ai/media/abc"),
    ],
)
async def test_download_rejects_large_insecure_or_non_pdf_media(
    pools: Pools, media: bytes, media_url: str
) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=media))
    whatsapp = _service(pools, transport)
    document = WhatsAppDocument(
        message_id="wamid.1",
        phone_number_id=SANDBOX_NUMBER_ID,
        sender_phone=_fresh_phone(),
        filename="bill.pdf",
        caption="",
        media_url=media_url,
        media_id=None,
        received_at=None,
    )

    with pytest.raises(KapsoMediaError):
        await whatsapp.download_document(document)
