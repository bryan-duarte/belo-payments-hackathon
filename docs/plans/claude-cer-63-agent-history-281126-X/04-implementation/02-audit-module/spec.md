# Audit module

| | |
|---|---|
| **What changes** | Every domain event is copied, with its evidence, into the hash chain. Two endpoints read and verify it. |
| **Who notices** | The console (History page) and anyone checking the chain. |
| **Files** | 12 new · 3 edited · 0 deleted |
| **Depends on** | [Audit database](../01-audit-database/spec.md), Wave 0 event bus |

## Today → Proposed

**Today.** The Wave 0 bus fans events out to the inbox channel. Nothing keeps a durable, independent copy.

**Proposed.**

1. `events.subscribe("audit", audit.capture)` with no type filter.
2. `capture` inserts the event into `product.audit_outbox` (`ON CONFLICT (event_id) DO NOTHING`) and wakes the relay. Nothing else runs inside the publisher.
3. `run_relay` (spawned in the lifespan) drains the outbox oldest first with `FOR UPDATE SKIP LOCKED`, every `BELO_AUDIT__RELAY_INTERVAL_S` or as soon as it is woken.
4. For each event, `AuditEvidence` fetches the operation (all decisions), the finished run (all steps) or the active policy through their clients.
5. `AuditLedger.append` takes `pg_advisory_xact_lock(6363)`, skips the event if its `event_id` is already chained, reads the head hash, computes `sha256(prev_hash + canonical_json(fields))` and inserts.
6. The first failure stops the batch (`attempts`, `last_error` saved) so the chain keeps arrival order.

## Files

| File | Change |
|---|---|
| `backend/modules/audit/{__init__,errors,models,ledger_models,hashing,ledger,repository,evidence,service}.py` | `NEW` |
| `backend/clients/audit.py`, `backend/contracts/audit.py`, `backend/api/routers/audit.py` | `NEW` |
| `backend/alembic/versions/product/a7de24029204_add_audit_outbox.py` | `NEW` (on `bb237deca4e2`) |
| `backend/container.py`, `backend/api/app.py`, `backend/api/routers/__init__.py` | `EDIT` |
| `backend/tests/test_audit.py` | `NEW` |

## API

| Route | Returns |
|---|---|
| `GET /audit/records?limit=50&before=<seq>` | The caller's records, newest first. |
| `GET /audit/verify` | `{is_intact, records_checked, head_hash, first_broken_seq, reason, pending_events, verified_at}` for the whole chain. No other owner's data. |

## Tests

- `ChainVerifier` accepts an intact chain and catches an edited or deleted record.
- A payment reaches the chain with its decision as evidence, and the chain verifies.
- The same event is recorded once; records are owner-scoped; concurrent appends stay linear.
- The app role gets `permission denied` on `UPDATE` and `DELETE`; the owner gets "append-only" on `UPDATE`, `DELETE` and `TRUNCATE`; a forked `prev_hash` is rejected.
