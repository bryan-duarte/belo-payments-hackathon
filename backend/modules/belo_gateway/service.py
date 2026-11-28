from datetime import datetime
from uuid import UUID

from contracts.belo import (
    BeloAccount,
    BeloCard,
    BeloTransaction,
    TransferFailure,
    TransferOrder,
    TransferReceipt,
    TransferResult,
)
from modules.belo_gateway.errors import (
    AccountCurrencyMismatchError,
    AccountNotFoundError,
    InsufficientFundsError,
)
from modules.belo_gateway.port import BeloBackend


class BeloGatewayService:
    def __init__(self, backend: BeloBackend) -> None:
        self._backend = backend

    async def list_accounts(self, owner_id: UUID) -> list[BeloAccount]:
        return await self._backend.list_accounts(owner_id)

    async def get_account(self, owner_id: UUID, account_id: str) -> BeloAccount:
        return await self._backend.get_account(owner_id, account_id)

    async def find_account(self, owner_id: UUID, account_id: str) -> BeloAccount | None:
        try:
            return await self._backend.get_account(owner_id, account_id)
        except AccountNotFoundError:
            return None

    async def transfer(self, owner_id: UUID, order: TransferOrder) -> TransferResult:
        try:
            receipt = await self._backend.transfer(owner_id, order)
        except InsufficientFundsError:
            return _failed(TransferFailure.INSUFFICIENT_FUNDS)
        except AccountNotFoundError:
            return _failed(TransferFailure.ACCOUNT_NOT_FOUND)
        except AccountCurrencyMismatchError:
            return _failed(TransferFailure.CURRENCY_MISMATCH)
        return TransferResult(receipt=receipt, failure=None)

    async def find_transfer(self, owner_id: UUID, reference: str) -> TransferReceipt | None:
        return await self._backend.find_transfer(owner_id, reference)

    async def list_transactions(self, owner_id: UUID, since: datetime) -> list[BeloTransaction]:
        return await self._backend.list_transactions(owner_id, since)

    async def list_cards(self, owner_id: UUID) -> list[BeloCard]:
        return await self._backend.list_cards(owner_id)

    async def set_card_frozen(self, owner_id: UUID, card_id: str, frozen: bool) -> BeloCard:
        return await self._backend.set_card_frozen(owner_id, card_id, frozen)


def _failed(failure: TransferFailure) -> TransferResult:
    return TransferResult(receipt=None, failure=failure)
