from decimal import Decimal

from contracts._base import StrictModel
from contracts.money import Currency


class AccountBalance(StrictModel):
    account_id: str
    currency: Currency
    available: Decimal
