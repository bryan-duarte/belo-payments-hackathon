from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Select, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.money import Currency, Money
from contracts.payments import (
    DecisionDraft,
    DecisionRecord,
    OperationRecord,
    OperationStatus,
    PaymentRequest,
)
from contracts.policy import RuleResult
from modules.payments.errors import OperationNotFoundError, OperationStateError
from modules.payments.models import OperationDecisionRow, OperationRow

NOTHING_SPENT = Decimal("0")
SPENDING_STATUSES = (OperationStatus.EXECUTING.value, OperationStatus.EXECUTED.value)
UNFINISHED_STATUSES = (
    OperationStatus.PROPOSED.value,
    OperationStatus.APPROVING.value,
    OperationStatus.EXECUTING.value,
)
ACQUIRE_OWNER_LOCK = text("SELECT pg_advisory_lock(hashtextextended(:owner_key, 0))")
RELEASE_OWNER_LOCK = text("SELECT pg_advisory_unlock(hashtextextended(:owner_key, 0))")
MONTH_PRECISION = "month"
DAY_PRECISION = "day"


class PaymentsRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def create(self, request: PaymentRequest) -> OperationRecord:
        row = OperationRow(
            owner_id=request.owner_id,
            run_id=request.run_id,
            kind=request.kind.value,
            account_id=request.account_id,
            counterparty=request.counterparty,
            amount=request.amount.amount,
            currency=request.amount.currency.value,
            reason=request.reason,
            agent_confidence=request.agent_confidence,
            status=OperationStatus.PROPOSED.value,
        )
        async with self._sessionmaker() as session, session.begin():
            session.add(row)
            await session.flush()
            await session.refresh(row)
        return _to_record(row, [])

    async def get(self, owner_id: UUID, operation_id: UUID) -> OperationRecord:
        records = await self._load(_owned_query(owner_id).where(OperationRow.id == operation_id))
        if not records:
            raise OperationNotFoundError(str(operation_id))
        return records[0]

    async def list_for_owner(
        self, owner_id: UUID, status: OperationStatus | None
    ) -> list[OperationRecord]:
        statement = _owned_query(owner_id).order_by(OperationRow.created_at.desc())
        if status is not None:
            statement = statement.where(OperationRow.status == status.value)
        return await self._load(statement)

    async def transition(
        self, operation: OperationRecord, target: OperationStatus
    ) -> OperationRecord:
        async with self._sessionmaker() as session, session.begin():
            moved = await _compare_and_set(session, operation.id, operation.status, target)
        if not moved:
            raise OperationStateError(str(operation.id))
        return operation.model_copy(update={"status": target})

    async def claim(
        self,
        owner_id: UUID,
        operation_id: UUID,
        expected: OperationStatus,
        target: OperationStatus,
    ) -> OperationRecord:
        async with self._sessionmaker() as session, session.begin():
            claimed = await _compare_and_set(
                session, operation_id, expected, target, owner_id=owner_id
            )
        if not claimed:
            await self.get(owner_id, operation_id)
            raise OperationStateError(str(operation_id))
        return await self.get(owner_id, operation_id)

    async def settle(
        self,
        operation: OperationRecord,
        expected: OperationStatus,
        target: OperationStatus,
        decision: DecisionDraft,
        transfer_id: str | None = None,
    ) -> OperationRecord:
        async with self._sessionmaker() as session, session.begin():
            settled = await _compare_and_set(
                session, operation.id, expected, target, transfer_id=transfer_id
            )
            if not settled:
                raise OperationStateError(str(operation.id))
            session.add(_to_decision_row(operation.id, decision))
        return await self.get(operation.owner_id, operation.id)

    async def month_spent(self, owner_id: UUID, currency: Currency) -> Decimal:
        return await self._spent_since(owner_id, currency, MONTH_PRECISION)

    async def day_spent(self, owner_id: UUID, currency: Currency) -> Decimal:
        return await self._spent_since(owner_id, currency, DAY_PRECISION)

    async def _spent_since(self, owner_id: UUID, currency: Currency, precision: str) -> Decimal:
        statement = select(func.coalesce(func.sum(OperationRow.amount), NOTHING_SPENT)).where(
            OperationRow.owner_id == owner_id,
            OperationRow.currency == currency.value,
            OperationRow.status.in_(SPENDING_STATUSES),
            OperationRow.created_at >= func.date_trunc(precision, func.now()),
        )
        async with self._sessionmaker() as session:
            return await session.scalar(statement)

    @asynccontextmanager
    async def owner_lock(self, owner_id: UUID) -> AsyncIterator[None]:
        lock_params = {"owner_key": f"payments:{owner_id}"}
        async with self._sessionmaker() as session:
            await session.execute(ACQUIRE_OWNER_LOCK, lock_params)
            try:
                yield
            finally:
                await session.execute(RELEASE_OWNER_LOCK, lock_params)

    async def list_unfinished(self) -> list[OperationRecord]:
        return await self._load(
            select(OperationRow).where(OperationRow.status.in_(UNFINISHED_STATUSES))
        )

    async def _load(self, statement: Select[tuple[OperationRow]]) -> list[OperationRecord]:
        async with self._sessionmaker() as session:
            operations = (await session.scalars(statement)).all()
            if not operations:
                return []
            decision_rows = (
                await session.scalars(
                    select(OperationDecisionRow)
                    .where(OperationDecisionRow.operation_id.in_([row.id for row in operations]))
                    .order_by(OperationDecisionRow.created_at, OperationDecisionRow.id)
                )
            ).all()
        decisions_by_operation: defaultdict[UUID, list[DecisionRecord]] = defaultdict(list)
        for decision_row in decision_rows:
            decisions_by_operation[decision_row.operation_id].append(_to_decision(decision_row))
        return [_to_record(row, decisions_by_operation[row.id]) for row in operations]


async def _compare_and_set(
    session: AsyncSession,
    operation_id: UUID,
    expected: OperationStatus,
    target: OperationStatus,
    owner_id: UUID | None = None,
    transfer_id: str | None = None,
) -> bool:
    statement = (
        update(OperationRow)
        .where(OperationRow.id == operation_id, OperationRow.status == expected.value)
        .values(status=target.value, updated_at=func.now())
        .returning(OperationRow.id)
    )
    if owner_id is not None:
        statement = statement.where(OperationRow.owner_id == owner_id)
    if transfer_id is not None:
        statement = statement.values(transfer_id=transfer_id)
    return (await session.scalar(statement)) is not None


def _owned_query(owner_id: UUID) -> Select[tuple[OperationRow]]:
    return select(OperationRow).where(OperationRow.owner_id == owner_id)


def _to_decision_row(operation_id: UUID, decision: DecisionDraft) -> OperationDecisionRow:
    return OperationDecisionRow(
        operation_id=operation_id,
        actor=decision.actor.value,
        verdict=decision.verdict.value,
        rule_results=[result.model_dump(mode="json") for result in decision.rule_results],
        explanation=decision.explanation,
        policy_id=decision.policy_id,
        policy_version=decision.policy_version,
        note=decision.note,
    )


def _to_decision(row: OperationDecisionRow) -> DecisionRecord:
    return DecisionRecord.model_validate(
        {
            "id": row.id,
            "operation_id": row.operation_id,
            "actor": row.actor,
            "verdict": row.verdict,
            "rule_results": [RuleResult.model_validate(result) for result in row.rule_results],
            "explanation": row.explanation,
            "policy_id": row.policy_id,
            "policy_version": row.policy_version,
            "note": row.note,
            "created_at": row.created_at,
        }
    )


def _to_record(row: OperationRow, decisions: list[DecisionRecord]) -> OperationRecord:
    request = PaymentRequest.model_validate(
        {
            "owner_id": row.owner_id,
            "run_id": row.run_id,
            "kind": row.kind,
            "account_id": row.account_id,
            "counterparty": row.counterparty,
            "amount": Money(amount=row.amount, currency=Currency(row.currency)),
            "reason": row.reason,
            "agent_confidence": row.agent_confidence,
        }
    )
    return OperationRecord.model_validate(
        {
            "id": row.id,
            "owner_id": row.owner_id,
            "run_id": row.run_id,
            "request": request,
            "status": row.status,
            "transfer_id": row.transfer_id,
            "decisions": decisions,
            "created_at": row.created_at,
        }
    )
