import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from contracts.whatsapp import WhatsAppLinkStatus
from core.config import KapsoSettings
from core.db import Pools
from modules.whatsapp_gateway import (
    WhatsAppGatewayService,
    WhatsAppNotRegisteredError,
    WhatsAppPhonesRepository,
)

SANDBOX_DISPLAY_NUMBER = "+56 9 2040 3095"
SANDBOX_API = "https://app.kapso.test/api/v1"


class FakeKapsoSandbox:
    """Answers the Kapso sandbox sessions API like the docs describe."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.created: list[dict] = []
        self.status = "pending_activation"

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.fail:
            return httpx.Response(503)
        assert request.headers["X-API-Key"] == "kapso-key"
        if request.method == "POST":
            self.created.append(json.loads(request.content))
            session_id = f"sess-{len(self.created)}"
        else:
            session_id = request.url.path.rsplit("/", 1)[-1]
        expires_at = (datetime.now(UTC) + timedelta(minutes=15)).isoformat()
        return httpx.Response(
            200,
            json={
                "data": {
                    "id": session_id,
                    "status": self.status,
                    "activation_code": f"ABC{len(self.created)}23",
                    "activation_link": "https://wa.me/56920403095?text=ABC123",
                    "expires_at": expires_at,
                    "activated_at": None,
                }
            },
        )


def _service(pools: Pools, kapso: FakeKapsoSandbox) -> WhatsAppGatewayService:
    return WhatsAppGatewayService(
        WhatsAppPhonesRepository(pools.product.sessionmaker),
        KapsoSettings(
            api_key=SecretStr("kapso-key"),
            sandbox_display_number=SANDBOX_DISPLAY_NUMBER,
            sandbox_api_url=SANDBOX_API,
        ),
        max_document_bytes=1024,
        transport=httpx.MockTransport(kapso.handle),
    )


def _fresh_phone() -> str:
    return f"+569{uuid4().int % 10**8:08d}"


async def test_register_creates_a_sandbox_session_with_an_activation_code(pools: Pools) -> None:
    kapso = FakeKapsoSandbox()
    whatsapp = _service(pools, kapso)
    phone = _fresh_phone()

    state = await whatsapp.register(uuid4(), phone)

    assert kapso.created == [{"whatsapp_sandbox_session": {"phone_number": phone}}]
    assert state.status is WhatsAppLinkStatus.PENDING
    assert state.activation is not None
    assert state.activation.code == "ABC123"
    assert state.activation.link == "https://wa.me/56920403095?text=ABC123"
    assert state.chat_link == "https://wa.me/56920403095"


async def test_registering_the_same_phone_keeps_the_valid_code(pools: Pools) -> None:
    kapso = FakeKapsoSandbox()
    whatsapp = _service(pools, kapso)
    owner_id, phone = uuid4(), _fresh_phone()

    await whatsapp.register(owner_id, phone)
    again = await whatsapp.register(owner_id, phone)

    assert len(kapso.created) == 1
    assert again.activation is not None and again.activation.code == "ABC123"


async def test_state_turns_active_when_kapso_reports_the_session_active(pools: Pools) -> None:
    kapso = FakeKapsoSandbox()
    whatsapp = _service(pools, kapso)
    owner_id = uuid4()
    await whatsapp.register(owner_id, _fresh_phone())

    kapso.status = "active"
    state = await whatsapp.state(owner_id)

    assert state.status is WhatsAppLinkStatus.ACTIVE
    assert state.activation is None
    assert state.activated_at is not None


async def test_new_activation_asks_kapso_for_a_fresh_code(pools: Pools) -> None:
    kapso = FakeKapsoSandbox()
    whatsapp = _service(pools, kapso)
    owner_id = uuid4()
    await whatsapp.register(owner_id, _fresh_phone())

    state = await whatsapp.new_activation(owner_id)

    assert len(kapso.created) == 2
    assert state.activation is not None and state.activation.code == "ABC223"


async def test_new_activation_without_a_phone_is_refused(pools: Pools) -> None:
    with pytest.raises(WhatsAppNotRegisteredError):
        await _service(pools, FakeKapsoSandbox()).new_activation(uuid4())


async def test_without_kapso_the_phone_stays_pending_with_no_code(pools: Pools) -> None:
    whatsapp = _service(pools, FakeKapsoSandbox(fail=True))

    state = await whatsapp.register(uuid4(), _fresh_phone())

    assert state.status is WhatsAppLinkStatus.PENDING
    assert state.activation is None
