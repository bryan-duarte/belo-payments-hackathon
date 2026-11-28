from collections.abc import AsyncIterator
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.audit import AuditRecord
from modules.audit.errors import AuditChainForkError
from modules.audit.hashing import GENESIS_HASH, ChainedFields, ChainLink, chain_hash
from modules.audit.ledger_models import AuditRecordRow

# Same key as the insert trigger in the audit migration. Serializes every append.
CHAIN_LOCK_KEY = 6363
TAKE_CHAIN_LOCK = text("SELECT pg_advisory_xact_lock(:key)")
CHECK_VIOLATION_SQLSTATE = "23514"


class AuditLedger:
    """The append-only hash chain in the audit database."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def append(self, fields: ChainedFields) -> AuditRecord | None:
        """Append one link. Returns None when the event is already in the chain."""
        try:
            async with self._sessionmaker() as session, session.begin():
                await session.execute(TAKE_CHAIN_LOCK, {"key": CHAIN_LOCK_KEY})
                already_recorded = await session.scalar(
                    select(AuditRecordRow.seq).where(AuditRecordRow.event_id == fields.event_id)
                )
                if already_recorded is not None:
                    return None
                head_hash = await session.scalar(
                    select(AuditRecordRow.hash).order_by(AuditRecordRow.seq.desc()).limit(1)
                )
                prev_hash = head_hash or GENESIS_HASH
                row = _to_row(fields, prev_hash)
                session.add(row)
                await session.flush()
                await session.refresh(row)
        except DBAPIError as error:
            if getattr(error.orig, "sqlstate", None) == CHECK_VIOLATION_SQLSTATE:
                raise AuditChainForkError(str(fields.event_id)) from error
            raise
        return _to_record(row)

    async def list_for_owner(
        self, owner_id: UUID, limit: int, before_seq: int | None
    ) -> list[AuditRecord]:
        query = select(AuditRecordRow).where(AuditRecordRow.owner_id == owner_id)
        if before_seq is not None:
            query = query.where(AuditRecordRow.seq < before_seq)
        query = query.order_by(AuditRecordRow.seq.desc()).limit(limit)
        async with self._sessionmaker() as session:
            rows = (await session.scalars(query)).all()
        return [_to_record(row) for row in rows]

    async def links(self, batch_size: int) -> AsyncIterator[list[ChainLink]]:
        """Every link in chain order, in batches, so verification never loads the whole table."""
        after_seq = 0
        while True:
            async with self._sessionmaker() as session:
                rows = (
                    await session.scalars(
                        select(AuditRecordRow)
                        .where(AuditRecordRow.seq > after_seq)
                        .order_by(AuditRecordRow.seq)
                        .limit(batch_size)
                    )
                ).all()
            if not rows:
                return
            yield [_to_link(row) for row in rows]
            after_seq = rows[-1].seq


def _to_row(fields: ChainedFields, prev_hash: str) -> AuditRecordRow:
    return AuditRecordRow(
        event_id=fields.event_id,
        event_type=fields.event_type,
        owner_id=fields.owner_id,
        subject_id=fields.subject_id,
        summary=fields.summary,
        payload=fields.payload,
        evidence=fields.evidence,
        occurred_at=fields.occurred_at,
        prev_hash=prev_hash,
        hash=chain_hash(prev_hash, fields),
    )


def _fields(row: AuditRecordRow) -> ChainedFields:
    return ChainedFields(
        event_id=row.event_id,
        event_type=row.event_type,
        owner_id=row.owner_id,
        subject_id=row.subject_id,
        summary=row.summary,
        payload=row.payload,
        evidence=row.evidence,
        occurred_at=row.occurred_at,
    )


def _to_link(row: AuditRecordRow) -> ChainLink:
    return ChainLink(seq=row.seq, fields=_fields(row), prev_hash=row.prev_hash, hash=row.hash)


def _to_record(row: AuditRecordRow) -> AuditRecord:
    return AuditRecord(
        seq=row.seq,
        event_id=row.event_id,
        event_type=row.event_type,
        owner_id=row.owner_id,
        subject_id=row.subject_id,
        summary=row.summary,
        payload=row.payload,
        evidence=row.evidence,
        occurred_at=row.occurred_at,
        recorded_at=row.recorded_at,
        prev_hash=row.prev_hash,
        hash=row.hash,
    )
