from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from contracts._base import StrictModel
from contracts.money import Currency, Money


class BeloAccount(StrictModel):
    account_id: str
    currency: Currency
    available: Decimal


class BeloCard(StrictModel):
    card_id: str
    label: str
    last4: str
    frozen: bool


class TransferOrder(StrictModel):
    account_id: str
    counterparty: str
    amount: Money
    reference: str


class TransferReceipt(StrictModel):
    transfer_id: str
    account_id: str
    counterparty: str
    amount: Money
    balance_after: Decimal
    executed_at: datetime


class TransactionDirection(StrEnum):
    DEBIT = "debit"
    CREDIT = "credit"


class BeloTransaction(StrictModel):
    transaction_id: str
    account_id: str
    counterparty: str
    direction: TransactionDirection
    amount: Money
    category: str | None
    balance_after: Decimal
    executed_at: datetime


class TransferFailure(StrEnum):
    INSUFFICIENT_FUNDS = "insufficient_funds"
    ACCOUNT_NOT_FOUND = "account_not_found"
    CURRENCY_MISMATCH = "currency_mismatch"


class TransferResult(StrictModel):
    receipt: TransferReceipt | None
    failure: TransferFailure | None
