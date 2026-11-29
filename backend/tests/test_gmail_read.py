import base64
import hashlib
import hmac
import json
import time
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr

from contracts.gmail import MailAttachment
from core.config import ComposioSettings
from core.db import Pools
from modules.mail_gateway import (
    ComposioSdk,
    GmailAttachmentTooLargeError,
    GmailConnectionsRepository,
    GmailNotConnectedError,
    GmailProviderError,
    GmailService,
    WebhookSignatureError,
)
from modules.mail_gateway.gmail_payloads import parse_message
from tests.fake_gmail_provider import FakeGmailProvider

WEBHOOK_SECRET = "test-webhook-secret"
MAX_ATTACHMENT_BYTES = 1_000
S3_URL = "https://s3.example/statement.pdf"
STATEMENT_EMAIL = {
    "messageId": "18f2a0c1d2e3f4a5",
    "threadId": "18f2a0c1d2e3f4a5",
    "messageTimestamp": "2026-11-03T12:30:00Z",
    "sender": "BCI <estados@bci.cl>",
    "subject": "Estado de cuenta tarjeta de credito",
    "messageText": "Su clave es su RUT sin digito verificador.",
    "labelIds": ["INBOX"],
    "attachmentList": [
        {
            "attachmentId": "ANGjdJ8-statement",
            "filename": "EstadoCuenta_202611.pdf",
            "mimeType": "application/pdf",
        }
    ],
}
TRIGGER_EMAIL = {
    "message_id": "18f2a0c1d2e3f4b6",
    "thread_id": "18f2a0c1d2e3f4b6",
    "message_timestamp": "1764160200000",
    "sender": "Enel <boletas@enel.cl>",
    "subject": "Tu boleta",
    "message_text": "Adjuntamos tu boleta.",
    "attachment_list": [{"attachment_id": "att-1", "name": "boleta.pdf"}],
}


@pytest.fixture
def provider() -> FakeGmailProvider:
    return FakeGmailProvider()


@pytest.fixture
def repository(pools: Pools) -> GmailConnectionsRepository:
    return GmailConnectionsRepository(pools.product.sessionmaker)


@pytest.fixture
def service(provider: FakeGmailProvider, repository: GmailConnectionsRepository) -> GmailService:
    settings = ComposioSettings(
        gmail_auth_config_id="ac_test", webhook_secret=SecretStr(WEBHOOK_SECRET)
    )
    return GmailService(provider, repository, settings, MAX_ATTACHMENT_BYTES)


@pytest.fixture
async def connected_owner(service: GmailService, provider: FakeGmailProvider) -> UUID:
    owner_id = uuid4()
    await service.start_connect(owner_id)
    await service.confirm(owner_id, provider.links[-1])
    return owner_id


def test_a_statement_email_parses_with_its_pdf_attachment() -> None:
    message = parse_message(STATEMENT_EMAIL)

    assert message is not None
    assert message.sender == "BCI <estados@bci.cl>"
    assert message.received_at.isoformat() == "2026-11-03T12:30:00+00:00"
    assert message.attachments == (
        MailAttachment(
            attachment_id="ANGjdJ8-statement",
            filename="EstadoCuenta_202611.pdf",
            mime_type="application/pdf",
        ),
    )


def test_a_trigger_payload_parses_with_snake_case_keys() -> None:
    message = parse_message(TRIGGER_EMAIL)

    assert message is not None
    assert message.message_id == "18f2a0c1d2e3f4b6"
    assert message.received_at.year == 2025
    assert message.attachments[0].filename == "boleta.pdf"
    assert message.attachments[0].mime_type is None


def test_a_message_without_date_does_not_parse() -> None:
    assert parse_message({"messageId": "x"}) is None


async def test_search_returns_parsed_messages(
    service: GmailService, provider: FakeGmailProvider, connected_owner: UUID
) -> None:
    provider.tool_outputs["GMAIL_FETCH_EMAILS"] = {
        "messages": [STATEMENT_EMAIL, {"messageId": "no-date"}],
        "nextPageToken": None,
    }

    messages = await service.search(connected_owner, "from:(bci.cl) filename:pdf", 10)

    assert [message.message_id for message in messages] == ["18f2a0c1d2e3f4a5"]
    slug, arguments = provider.executions[-1]
    assert slug == "GMAIL_FETCH_EMAILS"
    assert arguments["query"] == "from:(bci.cl) filename:pdf"
    assert arguments["verbose"] is True
    await service.disconnect(connected_owner)


async def test_search_reads_every_result_page(
    service: GmailService, provider: FakeGmailProvider, connected_owner: UUID
) -> None:
    second = {**STATEMENT_EMAIL, "messageId": "second-page"}
    provider.output_pages["GMAIL_FETCH_EMAILS"] = [
        {"messages": [STATEMENT_EMAIL], "nextPageToken": "page-2"},
        {"messages": [second], "nextPageToken": None},
    ]

    messages = await service.search(connected_owner, "filename:pdf", 1)

    assert [message.message_id for message in messages] == ["18f2a0c1d2e3f4a5", "second-page"]
    page_tokens = [arguments.get("page_token") for _, arguments in provider.executions[-2:]]
    assert page_tokens == [None, "page-2"]
    await service.disconnect(connected_owner)


async def test_search_needs_an_active_connection(service: GmailService) -> None:
    with pytest.raises(GmailNotConnectedError):
        await service.search(uuid4(), "has:attachment")


async def test_get_message_reads_the_full_message(
    service: GmailService, provider: FakeGmailProvider, connected_owner: UUID
) -> None:
    provider.tool_outputs["GMAIL_FETCH_MESSAGE_BY_MESSAGE_ID"] = STATEMENT_EMAIL

    message = await service.get_message(connected_owner, "18f2a0c1d2e3f4a5")

    assert message.subject == "Estado de cuenta tarjeta de credito"
    assert provider.executions[-1][1]["format"] == "full"
    await service.disconnect(connected_owner)


async def test_download_attachment_fetches_the_s3url(
    service: GmailService, provider: FakeGmailProvider, connected_owner: UUID
) -> None:
    provider.tool_outputs["GMAIL_GET_ATTACHMENT"] = {"file": {"s3url": S3_URL}}
    provider.files[S3_URL] = b"%PDF-1.7 statement"
    attachment = MailAttachment(
        attachment_id="ANGjdJ8-statement", filename="statement.pdf", mime_type=None
    )

    content = await service.download_attachment(connected_owner, "18f2a0c1d2e3f4a5", attachment)

    assert content.startswith(b"%PDF")
    await service.disconnect(connected_owner)


async def test_parse_webhook_maps_a_new_message_to_its_owner(
    service: GmailService,
    provider: FakeGmailProvider,
    repository: GmailConnectionsRepository,
    connected_owner: UUID,
) -> None:
    stored = await repository.by_owner(connected_owner)
    assert stored is not None
    provider.webhook_events.append(
        {
            "trigger_slug": "GMAIL_NEW_GMAIL_MESSAGE",
            "metadata": {"connected_account": {"id": stored.connected_account_id}},
            "payload": TRIGGER_EMAIL,
        }
    )
    provider.webhook_events.append(
        {
            "trigger_slug": "GMAIL_NEW_GMAIL_MESSAGE",
            "metadata": {"connected_account": {"id": "ca_unknown"}},
            "payload": TRIGGER_EMAIL,
        }
    )

    event = await service.parse_webhook(b"{}", {})
    unknown = await service.parse_webhook(b"{}", {})

    assert event is not None
    assert event.owner_id == connected_owner
    assert event.message.subject == "Tu boleta"
    assert unknown is None
    await service.disconnect(connected_owner)


async def test_mcp_session_returns_the_read_only_endpoint(
    service: GmailService, connected_owner: UUID
) -> None:
    endpoint = await service.mcp_session(connected_owner)

    assert endpoint.url == f"https://mcp.example/{connected_owner}"
    assert endpoint.headers == {"x-api-key": "session-key"}
    await service.disconnect(connected_owner)


def _signed_headers(body: bytes, secret: str) -> dict[str, str]:
    webhook_id, timestamp = "msg_1", str(int(time.time()))
    to_sign = f"{webhook_id}.{timestamp}.{body.decode()}".encode()
    signature = base64.b64encode(hmac.new(secret.encode(), to_sign, hashlib.sha256).digest())
    return {
        "webhook-id": webhook_id,
        "webhook-timestamp": timestamp,
        "webhook-signature": f"v1,{signature.decode()}",
    }


async def test_sdk_verifies_a_signed_webhook() -> None:
    sdk = ComposioSdk(ComposioSettings(api_key=SecretStr("test-key")))
    body = json.dumps(
        {
            "trigger_name": "GMAIL_NEW_GMAIL_MESSAGE",
            "connection_id": "ca_signed",
            "trigger_id": "ti_1",
            "payload": TRIGGER_EMAIL,
        }
    ).encode()

    trigger_event = await sdk.parse_webhook(
        body, _signed_headers(body, WEBHOOK_SECRET), WEBHOOK_SECRET
    )

    assert trigger_event["trigger_slug"] == "GMAIL_NEW_GMAIL_MESSAGE"
    assert trigger_event["metadata"]["connected_account"]["id"] == "ca_signed"
    with pytest.raises(WebhookSignatureError):
        await sdk.parse_webhook(body, _signed_headers(body, "wrong-secret"), WEBHOOK_SECRET)


def _file_server(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=b"%PDF" + b"0" * 2_000)


async def test_sdk_refuses_large_or_insecure_files() -> None:
    sdk = ComposioSdk(ComposioSettings(), http_transport=httpx.MockTransport(_file_server))

    small_enough = await sdk.fetch_file(S3_URL, 10_000)

    assert small_enough.startswith(b"%PDF")
    with pytest.raises(GmailAttachmentTooLargeError):
        await sdk.fetch_file(S3_URL, MAX_ATTACHMENT_BYTES)
    with pytest.raises(GmailProviderError):
        await sdk.fetch_file("http://s3.example/statement.pdf", 10_000)
