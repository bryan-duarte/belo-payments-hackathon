from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.policy import AgentPolicy, AgentPolicyUpdate
from modules.policy.errors import PolicyVersionConflictError
from modules.policy.models import AgentPolicyRow

FIRST_VERSION = 1


class PolicyRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def active(self, owner_id: UUID) -> AgentPolicy | None:
        async with self._sessionmaker() as session:
            row = await session.scalar(_active_query(owner_id))
        return _to_policy(row) if row is not None else None

    async def publish(self, owner_id: UUID, update: AgentPolicyUpdate) -> AgentPolicy:
        try:
            async with self._sessionmaker() as session, session.begin():
                current = await session.scalar(_active_query(owner_id).with_for_update())
                next_version = FIRST_VERSION if current is None else current.version + 1
                if current is not None:
                    current.active = False
                    await session.flush()
                row = _to_row(owner_id, next_version, update)
                session.add(row)
                await session.flush()
                await session.refresh(row)
        except IntegrityError as error:
            raise PolicyVersionConflictError(str(owner_id)) from error
        return _to_policy(row)


def _active_query(owner_id: UUID) -> Select[tuple[AgentPolicyRow]]:
    return select(AgentPolicyRow).where(AgentPolicyRow.owner_id == owner_id, AgentPolicyRow.active)


def _to_row(owner_id: UUID, version: int, update: AgentPolicyUpdate) -> AgentPolicyRow:
    serialized = update.model_dump(mode="json")
    return AgentPolicyRow(
        owner_id=owner_id,
        version=version,
        active=True,
        allowed_operations=sorted(serialized["allowed_operations"]),
        limits=serialized["limits"],
        blocked_counterparties=sorted(serialized["blocked_counterparties"]),
        counterparty_limits=serialized["counterparty_limits"],
        risk=serialized["risk"],
    )


def _to_policy(row: AgentPolicyRow) -> AgentPolicy:
    return AgentPolicy.model_validate(
        {
            "id": row.id,
            "version": row.version,
            "allowed_operations": row.allowed_operations,
            "limits": row.limits,
            "blocked_counterparties": row.blocked_counterparties,
            "counterparty_limits": row.counterparty_limits,
            "risk": row.risk,
            "created_at": row.created_at,
        }
    )
