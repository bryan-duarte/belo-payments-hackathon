from decimal import Decimal

from contracts._base import StrictModel
from contracts.money import Currency

STATEMENT_ACCOUNT_PREFIX = "stmt"


class AccountBalance(StrictModel):
    account_id: str
    currency: Currency
    available: Decimal


def statement_account_id(bank_slug: str, card_last4: str | None) -> str:
    return f"{STATEMENT_ACCOUNT_PREFIX}:{bank_slug}:{card_last4 or 'na'}"


def is_statement_account(account_id: str) -> bool:
    """A card statement row: it has no balance and no Belo action can touch it."""
    return account_id.startswith(f"{STATEMENT_ACCOUNT_PREFIX}:")
