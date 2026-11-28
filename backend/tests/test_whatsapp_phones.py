from uuid import uuid4

import pytest

from core.config import KapsoSettings
from core.db import Pools
from modules.whatsapp_gateway import (
    WhatsAppGatewayService,
    WhatsAppPhoneInvalidError,
    WhatsAppPhonesRepository,
    WhatsAppPhoneTakenError,
)

SANDBOX_DISPLAY_NUMBER = "+56 9 0000 0000"


def _service(pools: Pools) -> WhatsAppGatewayService:
    return WhatsAppGatewayService(
        WhatsAppPhonesRepository(pools.product.sessionmaker),
        KapsoSettings(sandbox_display_number=SANDBOX_DISPLAY_NUMBER),
        max_document_bytes=1024,
    )


def _fresh_phone() -> str:
    return f"+569{uuid4().int % 10**8:08d}"


async def test_register_normalizes_and_returns_the_sandbox_number(pools: Pools) -> None:
    whatsapp = _service(pools)
    owner_id = uuid4()
    phone = _fresh_phone()
    spaced_phone = f"{phone[:4]} {phone[4:8]}-{phone[8:]}"

    registered = await whatsapp.register(owner_id, spaced_phone)
    state = await whatsapp.state(owner_id)

    assert registered.phone == phone
    assert state == registered
    assert state.sandbox_display_number == SANDBOX_DISPLAY_NUMBER


async def test_second_owner_cannot_take_a_registered_phone(pools: Pools) -> None:
    whatsapp = _service(pools)
    phone = _fresh_phone()
    await whatsapp.register(uuid4(), phone)

    with pytest.raises(WhatsAppPhoneTakenError):
        await whatsapp.register(uuid4(), phone)


async def test_owner_can_replace_and_delete_the_phone(pools: Pools) -> None:
    whatsapp = _service(pools)
    owner_id = uuid4()
    await whatsapp.register(owner_id, _fresh_phone())
    replacement = _fresh_phone()

    replaced = await whatsapp.register(owner_id, replacement)
    removed = await whatsapp.unregister(owner_id)

    assert replaced.phone == replacement
    assert removed.phone is None
    assert (await whatsapp.state(owner_id)).phone is None


@pytest.mark.parametrize("raw_phone", ["56912345678", "+0123456789", "+56 9 abc"])
async def test_register_rejects_phones_without_a_valid_country_code(
    pools: Pools, raw_phone: str
) -> None:
    with pytest.raises(WhatsAppPhoneInvalidError):
        await _service(pools).register(uuid4(), raw_phone)
