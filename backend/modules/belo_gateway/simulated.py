from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.belo import (
    BeloAccount,
    BeloCard,
    BeloTransaction,
    TransactionDirection,
    TransferOrder,
    TransferReceipt,
)
from contracts.money import Currency, Money
from core.logging_config import get_logger
from modules.belo_gateway.errors import (
    AccountCurrencyMismatchError,
    AccountNotFoundError,
    CardNotFoundError,
    InsufficientFundsError,
)
from modules.belo_gateway.models import SimAccountRow, SimCardRow, SimTransferRow

logger = get_logger(__name__)


class SimulatedBeloBackend:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def list_accounts(self, owner_id: UUID) -> list[BeloAccount]:
        statement = (
            select(SimAccountRow)
            .where(SimAccountRow.owner_id == owner_id)
            .order_by(SimAccountRow.account_id)
        )
        async with self._sessionmaker() as session:
            rows = (await session.scalars(statement)).all()
        return [_to_account(row) for row in rows]

    async def get_account(self, owner_id: UUID, account_id: str) -> BeloAccount:
        async with self._sessionmaker() as session:
            row = await session.scalar(_account_query(owner_id, account_id))
        if row is None:
            raise AccountNotFoundError(account_id)
        return _to_account(row)

    async def transfer(self, owner_id: UUID, order: TransferOrder) -> TransferReceipt:
        try:
            return await self._debit_once(owner_id, order)
        except IntegrityError:
            concurrent_receipt = await self.find_transfer(owner_id, order.reference)
            if concurrent_receipt is None:
                raise
            return concurrent_receipt

    async def find_transfer(self, owner_id: UUID, reference: str) -> TransferReceipt | None:
        statement = (
            select(SimTransferRow, SimAccountRow.account_id)
            .join(SimAccountRow, SimAccountRow.id == SimTransferRow.sim_account_id)
            .where(SimTransferRow.owner_id == owner_id, SimTransferRow.reference == reference)
        )
        async with self._sessionmaker() as session:
            match = (await session.execute(statement)).first()
        if match is None:
            return None
        transfer, account_id = match
        return _to_receipt(transfer, account_id)

    async def _debit_once(self, owner_id: UUID, order: TransferOrder) -> TransferReceipt:
        async with self._sessionmaker() as session, session.begin():
            already_executed = await session.scalar(
                select(SimTransferRow).where(SimTransferRow.reference == order.reference)
            )
            if already_executed is not None:
                return _to_receipt(already_executed, order.account_id)
            account = await session.scalar(
                _account_query(owner_id, order.account_id).with_for_update()
            )
            _ensure_transferable(account, order)
            account.balance -= order.amount.amount
            transfer = SimTransferRow(
                owner_id=owner_id,
                sim_account_id=account.id,
                counterparty=order.counterparty,
                amount=order.amount.amount,
                currency=order.amount.currency.value,
                balance_after=account.balance,
                reference=order.reference,
            )
            session.add(transfer)
            await session.flush()
            await session.refresh(transfer)
        logger.info("sim_transfer_executed", transfer_id=str(transfer.id), owner_id=str(owner_id))
        return _to_receipt(transfer, order.account_id)

    async def list_transactions(self, owner_id: UUID, since: datetime) -> list[BeloTransaction]:
        statement = (
            select(SimTransferRow, SimAccountRow.account_id)
            .join(SimAccountRow, SimAccountRow.id == SimTransferRow.sim_account_id)
            .where(SimTransferRow.owner_id == owner_id, SimTransferRow.created_at >= since)
            .order_by(SimTransferRow.created_at.desc())
        )
        async with self._sessionmaker() as session:
            matches = (await session.execute(statement)).all()
        return [_to_transaction(transfer, account_id) for transfer, account_id in matches]

    async def list_cards(self, owner_id: UUID) -> list[BeloCard]:
        statement = (
            select(SimCardRow).where(SimCardRow.owner_id == owner_id).order_by(SimCardRow.card_id)
        )
        async with self._sessionmaker() as session:
            rows = (await session.scalars(statement)).all()
        return [_to_card(row) for row in rows]

    async def set_card_frozen(self, owner_id: UUID, card_id: str, frozen: bool) -> BeloCard:
        statement = select(SimCardRow).where(
            SimCardRow.owner_id == owner_id, SimCardRow.card_id == card_id
        )
        async with self._sessionmaker() as session, session.begin():
            card = await session.scalar(statement.with_for_update())
            if card is None:
                raise CardNotFoundError(card_id)
            card.frozen = frozen
        return _to_card(card)


def _account_query(owner_id: UUID, account_id: str) -> Select[tuple[SimAccountRow]]:
    return select(SimAccountRow).where(
        SimAccountRow.owner_id == owner_id, SimAccountRow.account_id == account_id
    )


def _ensure_transferable(account: SimAccountRow | None, order: TransferOrder) -> None:
    if account is None:
        raise AccountNotFoundError(order.account_id)
    if account.currency != order.amount.currency:
        raise AccountCurrencyMismatchError(order.account_id)
    if account.balance < order.amount.amount:
        raise InsufficientFundsError(order.account_id)


def _to_account(row: SimAccountRow) -> BeloAccount:
    return BeloAccount(
        account_id=row.account_id, currency=Currency(row.currency), available=row.balance
    )


def _to_card(row: SimCardRow) -> BeloCard:
    return BeloCard(card_id=row.card_id, label=row.label, last4=row.last4, frozen=row.frozen)


def _to_receipt(row: SimTransferRow, account_id: str) -> TransferReceipt:
    return TransferReceipt(
        transfer_id=str(row.id),
        account_id=account_id,
        counterparty=row.counterparty,
        amount=Money(amount=row.amount, currency=Currency(row.currency)),
        balance_after=row.balance_after,
        executed_at=row.created_at,
    )


def _to_transaction(row: SimTransferRow, account_id: str) -> BeloTransaction:
    return BeloTransaction(
        transaction_id=str(row.id),
        account_id=account_id,
        counterparty=row.counterparty,
        direction=TransactionDirection(row.direction),
        amount=Money(amount=row.amount, currency=Currency(row.currency)),
        category=row.category,
        balance_after=row.balance_after,
        executed_at=row.created_at,
    )
