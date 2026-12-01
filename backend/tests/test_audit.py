import asyncio
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import psycopg
import pytest

from container import Clients, build_clients
from contracts.events import DomainEvent, DomainEventType
from contracts.money import Currency, Money
from contracts.payments import PaymentRequest
from core.background import ExecutionRegistry
from core.config import Settings
from core.db import Checkpointers, Pools, to_sync_dsn
from modules.audit import AuditLedger
from modules.audit.hashing import GENESIS_HASH, ChainedFields, ChainLink, ChainVerifier, chain_hash


@pytest.fixture
async def clients(pools: Pools) -> AsyncIterator[Clients]:
    settings = Settings()
    checkpointers = Checkpointers(settings.db)
    await checkpointers.open()
    registry = ExecutionRegistry()
    yield await build_clients(settings, pools, checkpointers, registry)
    await registry.shutdown()
    await checkpointers.close()


def _fields(owner_id: UUID, summary: str = "test") -> ChainedFields:
    return ChainedFields(
        event_id=uuid4(),
        event_type=DomainEventType.RUN_STARTED.value,
        owner_id=owner_id,
        subject_id=uuid4(),
        summary=summary,
        payload={"instruction": "pay netflix", "amount": 0.7, "nested": {"b": 1, "a": "ñ"}},
        evidence={},
        occurred_at=datetime.now(UTC),
    )


def _links(count: int) -> list[ChainLink]:
    links: list[ChainLink] = []
    prev_hash = GENESIS_HASH
    for seq in range(1, count + 1):
        fields = _fields(uuid4(), summary=f"event {seq}")
        link_hash = chain_hash(prev_hash, fields)
        links.append(ChainLink(seq=seq, fields=fields, prev_hash=prev_hash, hash=link_hash))
        prev_hash = link_hash
    return links


def test_verifier_accepts_an_intact_chain() -> None:
    verifier = ChainVerifier()
    links = _links(3)
    assert verifier.feed(links)
    assert verifier.records_checked == 3
    assert verifier.head_hash == links[-1].hash


def test_verifier_catches_an_edited_record() -> None:
    links = _links(3)
    edited = replace(links[1].fields, summary="nothing happened here")
    links[1] = replace(links[1], fields=edited)
    verifier = ChainVerifier()
    assert not verifier.feed(links)
    assert verifier.broken is not None
    assert verifier.broken.seq == 2
    assert verifier.records_checked == 1


def test_verifier_catches_a_deleted_record() -> None:
    links = _links(3)
    del links[1]
    verifier = ChainVerifier()
    assert not verifier.feed(links)
    assert verifier.broken is not None
    assert verifier.broken.seq == 3


async def test_payment_reaches_the_audit_chain_with_its_decision(
    clients: Clients, owner_id: UUID
) -> None:
    operation = await clients.payments.request_payment(
        PaymentRequest(
            owner_id=owner_id,
            run_id=None,
            account_id="usd-main",
            counterparty="Netflix",
            amount=Money(amount=Decimal("15"), currency=Currency.USD),
            reason="Monthly streaming",
        )
    )
    await clients.audit.relay_once()
    records = await clients.audit.list_records(owner_id, limit=10)
    operation_records = [record for record in records if record.subject_id == operation.id]
    assert len(operation_records) == 1
    record = operation_records[0]
    assert record.event_type == DomainEventType.OPERATION_PENDING_APPROVAL.value
    evidence_operation = record.evidence["operation"]
    assert isinstance(evidence_operation, dict)
    decisions = evidence_operation["decisions"]
    assert isinstance(decisions, list)
    assert decisions[-1]["verdict"] == "review"
    assert decisions[-1]["explanation"]
    verification = await clients.audit.verify()
    assert verification.is_intact
    assert verification.head_hash is not None


async def test_the_same_event_is_recorded_once(clients: Clients) -> None:
    owner_id = uuid4()
    event = DomainEvent(
        type=DomainEventType.RUN_STARTED,
        owner_id=owner_id,
        subject_id=uuid4(),
        summary="Pay Netflix",
        payload={"instruction": "Pay Netflix"},
    )
    await clients.audit.capture(event)
    await clients.audit.capture(event)
    await clients.audit.relay_once()
    await clients.audit.capture(event)
    await clients.audit.relay_once()
    records = await clients.audit.list_records(owner_id, limit=10)
    assert [record.event_id for record in records] == [event.event_id]
    assert records[0].evidence == {}


async def test_records_are_scoped_to_their_owner(clients: Clients) -> None:
    owner_id = uuid4()
    await clients.events.publish(
        DomainEvent(
            type=DomainEventType.RUN_STARTED,
            owner_id=uuid4(),
            subject_id=None,
            summary="someone else",
        )
    )
    await clients.audit.relay_once()
    assert await clients.audit.list_records(owner_id, limit=10) == []


async def test_concurrent_appends_keep_one_linear_chain(pools: Pools) -> None:
    ledger = AuditLedger(pools.audit.sessionmaker)
    owner_id = uuid4()
    appended = await asyncio.gather(*(ledger.append(_fields(owner_id)) for _ in range(5)))
    assert all(record is not None for record in appended)
    records = sorted(await ledger.list_for_owner(owner_id, 10, None), key=lambda r: r.seq)
    for previous, current in zip(records, records[1:], strict=False):
        if current.seq == previous.seq + 1:
            assert current.prev_hash == previous.hash


async def test_app_role_cannot_rewrite_history(pools: Pools) -> None:
    record = await AuditLedger(pools.audit.sessionmaker).append(_fields(uuid4()))
    assert record is not None
    app_dsn = to_sync_dsn(Settings().db.audit_url)
    for statement in (
        "UPDATE audit_records SET summary = 'edited' WHERE seq = %s",
        "DELETE FROM audit_records WHERE seq = %s",
    ):
        with (
            pytest.raises(psycopg.errors.InsufficientPrivilege),
            psycopg.connect(app_dsn) as connection,
        ):
            connection.execute(statement, (record.seq,))


async def test_triggers_block_the_owner_too(pools: Pools) -> None:
    record = await AuditLedger(pools.audit.sessionmaker).append(_fields(uuid4()))
    assert record is not None
    admin_dsn = to_sync_dsn(Settings().db.audit_admin_url)
    for statement in (
        "UPDATE audit_records SET summary = 'edited' WHERE seq = %s",
        "DELETE FROM audit_records WHERE seq = %s",
        "TRUNCATE audit_records",
    ):
        with (
            pytest.raises(psycopg.errors.InsufficientPrivilege, match="append-only"),
            psycopg.connect(admin_dsn) as connection,
        ):
            connection.execute(statement, (record.seq,) if "%s" in statement else None)


async def test_insert_that_forks_the_chain_is_rejected(pools: Pools) -> None:
    ledger = AuditLedger(pools.audit.sessionmaker)
    await ledger.append(_fields(uuid4()))
    fields = _fields(uuid4())
    app_dsn = to_sync_dsn(Settings().db.audit_url)
    with (
        pytest.raises(psycopg.errors.CheckViolation, match="fork"),
        psycopg.connect(app_dsn) as connection,
    ):
        connection.execute(
            "INSERT INTO audit_records (event_id, event_type, owner_id, summary, payload, "
            "evidence, occurred_at, prev_hash, hash) "
            "VALUES (%s, 'run.started', %s, 'forged', '{}', '{}', now(), %s, %s)",
            (fields.event_id, fields.owner_id, GENESIS_HASH, chain_hash(GENESIS_HASH, fields)),
        )
