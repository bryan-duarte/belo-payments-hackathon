from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from core.db.base import ProductBase

MONEY_PRECISION = 20
MONEY_SCALE = 6


def money_column() -> Mapped[Decimal]:
    return mapped_column(Numeric(MONEY_PRECISION, MONEY_SCALE))


class SimAccountRow(ProductBase):
    __tablename__ = "sim_accounts"
    __table_args__ = (UniqueConstraint("owner_id", "account_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    account_id: Mapped[str]
    currency: Mapped[str]
    balance: Mapped[Decimal] = money_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SimCardRow(ProductBase):
    __tablename__ = "sim_cards"
    __table_args__ = (UniqueConstraint("owner_id", "card_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    card_id: Mapped[str]
    label: Mapped[str]
    last4: Mapped[str]
    frozen: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SimTransferRow(ProductBase):
    __tablename__ = "sim_transfers"
    __table_args__ = (Index("ix_sim_transfers_owner_created", "owner_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    sim_account_id: Mapped[UUID] = mapped_column(ForeignKey("sim_accounts.id"))
    counterparty: Mapped[str]
    amount: Mapped[Decimal] = money_column()
    currency: Mapped[str]
    direction: Mapped[str] = mapped_column(default="debit", server_default="debit")
    category: Mapped[str | None]
    balance_after: Mapped[Decimal] = money_column()
    reference: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BeloOAuthClientRow(ProductBase):
    __tablename__ = "belo_oauth_clients"

    issuer: Mapped[str] = mapped_column(primary_key=True)
    redirect_uri: Mapped[str]
    client_id: Mapped[str]
    client_secret_enc: Mapped[str | None]
    token_endpoint_auth_method: Mapped[str]
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class BeloConnectionRow(ProductBase):
    __tablename__ = "belo_connections"

    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    issuer: Mapped[str]
    client_id: Mapped[str]
    access_token_enc: Mapped[str]
    refresh_token_enc: Mapped[str | None]
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scope: Mapped[str] = mapped_column(default="", server_default="")
    status: Mapped[str]
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class BeloOAuthStateRow(ProductBase):
    __tablename__ = "belo_oauth_states"

    state: Mapped[str] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    issuer: Mapped[str]
    client_id: Mapped[str]
    code_verifier_enc: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
