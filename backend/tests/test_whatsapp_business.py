import json
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from contracts.whatsapp import WhatsAppConnectionMode, WhatsAppLinkStatus
from core.config import KapsoSettings
from core.db import Pools
from modules.whatsapp_gateway import (
    WhatsAppBusinessUnavailableError,
    WhatsAppGatewayService,
    WhatsAppPhonesRepository,
    WhatsAppSetupMismatchError,
)
from tests.test_whatsapp_webhooks import _document_payload, _signed

WEBHOOK_URL = "https://api.kalendium.test/webhooks/whatsapp"
SANDBOX_NUMBER_ID = "sandbox-number-1"


class FakeKapsoPlatform:
    """Answers the Kapso platform API used by blinka's own-number flow."""

    def __init__(self) -> None:
        self.customers: list[dict] = []
        self.setup_links: list[dict] = []
        self.webhooks: list[dict] = []
        self.numbers: dict[str, dict] = {}

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/platform/v1")
        body = json.loads(request.content) if request.content else {}
        if request.method == "POST" and path == "/customers":
            self.customers.append(body["customer"])
            return httpx.Response(201, json={"data": {"id": f"cust-{len(self.customers)}"}})
        if request.method == "POST" and path.endswith("/setup_links"):
            self.setup_links.append(body["setup_link"])
            link_id = f"link-{len(self.setup_links)}"
            url = f"https://app.kapso.ai/whatsapp/setup/{link_id}"
            return httpx.Response(201, json={"data": {"id": link_id, "url": url}})
        if request.method == "GET" and path == "/whatsapp/phone_numbers":
            number = self.numbers.get(request.url.params["phone_number_id"])
            return httpx.Response(200, json={"data": [number] if number else []})
        if path.endswith("/webhooks") and request.method == "GET":
            return httpx.Response(200, json={"data": self.webhooks})
        if path.endswith("/webhooks") and request.method == "POST":
            self.webhooks.append(body["whatsapp_webhook"])
            return httpx.Response(201, json={"data": {"id": f"hook-{len(self.webhooks)}"}})
        return httpx.Response(404)


def _service(pools: Pools, kapso: FakeKapsoPlatform, webhook_url: str = WEBHOOK_URL):
    return WhatsAppGatewayService(
        WhatsAppPhonesRepository(pools.product.sessionmaker),
        KapsoSettings(
            api_key=SecretStr("kapso-key"),
            webhook_secret=SecretStr("test-webhook-secret"),
            webhook_url=webhook_url,
            sandbox_phone_number_id=SANDBOX_NUMBER_ID,
            sandbox_display_number="+56 9 2040 3095",
        ),
        max_document_bytes=1024 * 1024,
        transport=httpx.MockTransport(kapso.handle),
        console_url="https://kalendium.test",
    )


def _business_number(kapso: FakeKapsoPlatform, customer_id: str) -> tuple[str, str]:
    phone_number_id = f"pn-{uuid4().hex[:10]}"
    phone = f"+569{uuid4().int % 10**8:08d}"
    kapso.numbers[phone_number_id] = {
        "phone_number_id": phone_number_id,
        "customer_id": customer_id,
        "display_phone_number": f"{phone[:3]} {phone[3:4]} {phone[4:8]} {phone[8:]}",
    }
    return phone_number_id, phone


async def test_start_creates_a_customer_and_a_setup_link_back_to_the_console(
    pools: Pools,
) -> None:
    kapso = FakeKapsoPlatform()
    owner_id = uuid4()

    started = await _service(pools, kapso).start_business_connection(owner_id, "ana@x.cl")

    assert started.redirect_url == "https://app.kapso.ai/whatsapp/setup/link-1"
    assert kapso.customers == [{"name": "ana@x.cl", "external_customer_id": str(owner_id)}]
    assert kapso.setup_links[0]["success_redirect_url"] == (
        "https://kalendium.test/connect/whatsapp/callback"
    )
    assert kapso.setup_links[0]["allowed_connection_types"] == ["coexistence", "dedicated"]


async def test_confirm_links_the_number_and_registers_its_webhook_once(pools: Pools) -> None:
    kapso = FakeKapsoPlatform()
    whatsapp = _service(pools, kapso)
    owner_id = uuid4()
    await whatsapp.start_business_connection(owner_id, "ana@x.cl")
    phone_number_id, phone = _business_number(kapso, "cust-1")

    state = await whatsapp.confirm_business_number(owner_id, "link-1", phone_number_id)
    again = await whatsapp.confirm_business_number(owner_id, "link-1", phone_number_id)

    assert state.status is WhatsAppLinkStatus.ACTIVE
    assert state.mode is WhatsAppConnectionMode.OWN_NUMBER
    assert state.phone == phone
    assert again == state
    assert [hook["url"] for hook in kapso.webhooks] == [WEBHOOK_URL]


async def test_confirm_refuses_another_setup_link_or_someone_elses_number(pools: Pools) -> None:
    kapso = FakeKapsoPlatform()
    whatsapp = _service(pools, kapso)
    owner_id = uuid4()
    await whatsapp.start_business_connection(owner_id, "ana@x.cl")
    foreign_number_id, _ = _business_number(kapso, "cust-other")

    with pytest.raises(WhatsAppSetupMismatchError):
        await whatsapp.confirm_business_number(owner_id, "link-9", foreign_number_id)
    with pytest.raises(WhatsAppSetupMismatchError):
        await whatsapp.confirm_business_number(owner_id, "link-1", foreign_number_id)


async def test_without_a_public_webhook_url_the_own_number_path_is_off(pools: Pools) -> None:
    whatsapp = _service(pools, FakeKapsoPlatform(), webhook_url="")

    assert (await whatsapp.state(uuid4())).own_number_available is False
    with pytest.raises(WhatsAppBusinessUnavailableError):
        await whatsapp.start_business_connection(uuid4(), "ana@x.cl")


async def test_documents_sent_to_a_linked_business_number_route_to_its_owner(
    pools: Pools,
) -> None:
    kapso = FakeKapsoPlatform()
    whatsapp = _service(pools, kapso)
    owner_id = uuid4()
    await whatsapp.start_business_connection(owner_id, "ana@x.cl")
    phone_number_id, _ = _business_number(kapso, "cust-1")
    await whatsapp.confirm_business_number(owner_id, "link-1", phone_number_id)
    payload = _document_payload(f"+569{uuid4().int % 10**8:08d}")
    payload["phone_number_id"] = phone_number_id
    payload["conversation"]["phone_number_id"] = phone_number_id

    routed = await whatsapp.parse_webhook(*_signed(payload))

    assert [routed_owner for routed_owner, _ in routed] == [owner_id]
