import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

GENESIS_HASH = "0" * 64


@dataclass(frozen=True)
class ChainedFields:
    """The part of an audit record that the hash covers. `seq` and `recorded_at` are left out:
    the database assigns them, and the `prev_hash` link already fixes the order."""

    event_id: UUID
    event_type: str
    owner_id: UUID
    subject_id: UUID | None
    summary: str
    payload: dict[str, object]
    evidence: dict[str, object]
    occurred_at: datetime


@dataclass(frozen=True)
class ChainLink:
    seq: int
    fields: ChainedFields
    prev_hash: str
    hash: str


@dataclass(frozen=True)
class ChainBreak:
    seq: int
    reason: str


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def chain_hash(prev_hash: str, fields: ChainedFields) -> str:
    body = {
        "event_id": str(fields.event_id),
        "event_type": fields.event_type,
        "owner_id": str(fields.owner_id),
        "subject_id": str(fields.subject_id) if fields.subject_id else None,
        "summary": fields.summary,
        "payload": fields.payload,
        "evidence": fields.evidence,
        "occurred_at": fields.occurred_at.astimezone(UTC).isoformat(timespec="microseconds"),
    }
    return hashlib.sha256((prev_hash + canonical_json(body)).encode()).hexdigest()


class ChainVerifier:
    """Walks links in `seq` order and stops at the first one that does not fit the chain."""

    def __init__(self) -> None:
        self.expected_prev_hash = GENESIS_HASH
        self.records_checked = 0
        self.broken: ChainBreak | None = None

    @property
    def head_hash(self) -> str | None:
        return None if self.records_checked == 0 else self.expected_prev_hash

    def feed(self, links: Iterable[ChainLink]) -> bool:
        for link in links:
            self.broken = self._check(link)
            if self.broken is not None:
                return False
            self.expected_prev_hash = link.hash
            self.records_checked += 1
        return True

    def _check(self, link: ChainLink) -> ChainBreak | None:
        if link.prev_hash != self.expected_prev_hash:
            return ChainBreak(link.seq, "prev_hash does not match the previous record")
        if chain_hash(link.prev_hash, link.fields) != link.hash:
            return ChainBreak(link.seq, "content does not match its hash")
        return None
