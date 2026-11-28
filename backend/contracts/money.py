from decimal import Decimal
from enum import StrEnum

from contracts._base import StrictModel


class Currency(StrEnum):
    ARS = "ARS"
    USD = "USD"
    USDC = "USDC"
    BRL = "BRL"
    MXN = "MXN"
    COP = "COP"
    CLP = "CLP"


class Money(StrictModel):
    amount: Decimal
    currency: Currency
