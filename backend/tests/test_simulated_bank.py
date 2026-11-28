from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from contracts.belo import TransferOrder
from contracts.money import Currency, Money
from core.db import Pools
from modules.belo_gateway import InsufficientFundsError, SimulatedBeloBackend

USD_ACCOUNT = "usd-main"


def _order(amount: str) -> TransferOrder:
    return TransferOrder(
        account_id=USD_ACCOUNT,
        counterparty="Netflix",
        amount=Money(amount=Decimal(amount), currency=Currency.USD),
        reference=str(uuid4()),
    )


async def test_overdraft_raises_and_changes_nothing(pools: Pools, owner_id: UUID) -> None:
    bank = SimulatedBeloBackend(pools.product.sessionmaker)
    with pytest.raises(InsufficientFundsError):
        await bank.transfer(owner_id, _order("300.01"))
    account = await bank.get_account(owner_id, USD_ACCOUNT)
    assert account.available == Decimal("300")


async def test_transfer_debits_once_per_reference(pools: Pools, owner_id: UUID) -> None:
    bank = SimulatedBeloBackend(pools.product.sessionmaker)
    order = _order("40")
    first_receipt = await bank.transfer(owner_id, order)
    replayed_receipt = await bank.transfer(owner_id, order)
    account = await bank.get_account(owner_id, USD_ACCOUNT)
    assert first_receipt.transfer_id == replayed_receipt.transfer_id
    assert account.available == Decimal("260")
