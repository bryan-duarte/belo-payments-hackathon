import asyncio
from datetime import UTC, datetime
from uuid import UUID

from contracts.audit import AuditRecord, ChainVerification
from contracts.events import DomainEvent
from core.config import AuditSettings
from core.logging_config import get_logger
from modules.audit.evidence import AuditEvidence
from modules.audit.hashing import ChainedFields, ChainVerifier
from modules.audit.ledger import AuditLedger
from modules.audit.repository import AuditOutboxRepository

logger = get_logger(__name__)

AUDIT_SUBSCRIBER = "audit"


class AuditService:
    """Copies every domain event to the tamper-evident audit database.

    `capture` is the event-bus handler: it only writes the event to the outbox and wakes the
    relay. `run_relay` drains the outbox into the hash chain in the background, so a slow or
    unavailable audit database never slows a payment and no event is lost on restart.
    """

    def __init__(
        self,
        outbox: AuditOutboxRepository,
        ledger: AuditLedger,
        evidence: AuditEvidence,
        settings: AuditSettings,
    ) -> None:
        self._outbox = outbox
        self._ledger = ledger
        self._evidence = evidence
        self._settings = settings
        self._wake = asyncio.Event()

    async def capture(self, event: DomainEvent) -> None:
        await self._outbox.enqueue(event)
        self._wake.set()

    async def relay_once(self) -> int:
        return await self._outbox.drain(self._settings.relay_batch_size, self._append)

    async def run_relay(self) -> None:
        logger.info("audit_relay_started")
        while True:
            moved = await self._relay_safely()
            if moved >= self._settings.relay_batch_size:
                continue
            await self._sleep_until_woken()

    async def list_records(
        self, owner_id: UUID, limit: int, before_seq: int | None
    ) -> list[AuditRecord]:
        return await self._ledger.list_for_owner(owner_id, limit, before_seq)

    async def verify(self) -> ChainVerification:
        verifier = ChainVerifier()
        async for links in self._ledger.links(self._settings.verify_batch_size):
            if not verifier.feed(links):
                break
        broken = verifier.broken
        if broken is not None:
            logger.error("audit_chain_broken", seq=broken.seq, reason=broken.reason)
        return ChainVerification(
            is_intact=broken is None,
            records_checked=verifier.records_checked,
            head_hash=verifier.head_hash,
            first_broken_seq=broken.seq if broken else None,
            reason=broken.reason if broken else None,
            pending_events=await self._outbox.pending_count(),
            verified_at=datetime.now(UTC),
        )

    async def _append(self, event: DomainEvent) -> None:
        evidence = await self._evidence.collect(event)
        await self._ledger.append(
            ChainedFields(
                event_id=event.event_id,
                event_type=event.type.value,
                owner_id=event.owner_id,
                subject_id=event.subject_id,
                summary=event.summary,
                payload=event.payload,
                evidence=evidence,
                occurred_at=event.occurred_at,
            )
        )

    async def _relay_safely(self) -> int:
        try:
            return await self.relay_once()
        except Exception:
            logger.exception("audit_relay_pass_failed")
            return 0

    async def _sleep_until_woken(self) -> None:
        try:
            await asyncio.wait_for(self._wake.wait(), timeout=self._settings.relay_interval_s)
        except TimeoutError:
            pass
        self._wake.clear()
