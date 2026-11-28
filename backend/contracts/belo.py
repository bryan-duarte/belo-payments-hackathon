from datetime import datetime
from decimal import Decimal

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
