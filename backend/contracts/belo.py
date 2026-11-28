from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from contracts._base import ApiModel, StrictModel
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
    balance_after: Decimal | None
    executed_at: datetime


class TransferFailure(StrEnum):
    INSUFFICIENT_FUNDS = "insufficient_funds"
    ACCOUNT_NOT_FOUND = "account_not_found"
    CURRENCY_MISMATCH = "currency_mismatch"


class TransferResult(StrictModel):
    receipt: TransferReceipt | None
    failure: TransferFailure | None


class BeloConnectionStatus(StrEnum):
    CONNECTED = "connected"
    NEEDS_RECONNECT = "needs_reconnect"
    DISCONNECTED = "disconnected"


class BeloConnectionState(ApiModel):
    status: BeloConnectionStatus
    scopes: list[str]
    can_operate: bool | None
    connected_at: datetime | None


class BeloConnectStart(ApiModel):
    authorize_url: str


class BeloConnectFailure(StrEnum):
    ACCESS_DENIED = "access_denied"
    EXPIRED_STATE = "expired_state"
    ISSUER_MISMATCH = "issuer_mismatch"
    EXCHANGE_FAILED = "exchange_failed"
    OAUTH_ERROR = "oauth_error"


class BeloConnectResult(StrictModel):
    owner_id: UUID | None
    failure: BeloConnectFailure | None


class BeloTokens(StrictModel):
    access_token: str
    refresh_token: str | None
    expires_at: datetime | None
    scopes: list[str]


class BeloToolKind(StrEnum):
    READ = "read"
    MONEY = "money"
    UNKNOWN = "unknown"
