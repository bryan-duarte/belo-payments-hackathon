# Implementation Tasks

## Task Breakdown

> [!NOTE]
> Migrations were created with `uv run alembic -n <chain> revision --autogenerate` and then extended by hand with the triggers, grants and pgaudit setup, because autogenerate does not emit them.

### [Audit database](04-implementation/01-audit-database/spec.md)
- [x] Add `postgres-audit` (pgaudit preloaded) to `docker-compose.yml`
- [x] Add `BELO_DB__AUDIT_URL`, `BELO_DB__AUDIT_ADMIN_URL` and `AuditSettings`
- [x] Add `AuditBase`, the `audit` pool and the third Alembic chain
- [x] Create the writer role and the app login role in `core.db.bootstrap`
- [x] Write the audit migration: table, append-only triggers, chain guard, grants, pgaudit
- [x] **Commit.** `feat(audit): add append-only audit database with hash chain guard` ← after steps 1-5

### [Audit module](04-implementation/02-audit-module/spec.md)
- [x] Write `hashing.py` (canonical JSON, `chain_hash`, `ChainVerifier`)
- [x] Write `AuditLedger` (locked append, owner listing, batched links)
- [x] Write `AuditOutboxRepository` and the product migration for `audit_outbox`
- [x] Write `AuditEvidence` and `AuditService` (capture, relay, verify)
- [x] Wire `AuditClient` in `container.py`, subscribe to the bus, start the relay in the lifespan
- [x] Add `GET /audit/records` and `GET /audit/verify`
- [x] Add `tests/test_audit.py`
- [x] **Commit.** `feat(audit): copy every domain event to the audit chain through an outbox` ← after steps 6-12

### [History page](04-implementation/03-history-page/spec.md)
- [x] Add `AuditRecord` and `ChainVerification` types and API calls
- [x] Add the History page and `ChainBadge`
- [x] **Commit.** `feat(console): add history page with chain verified badge` ← after steps 13-14

### Plan
- [x] **Commit.** `docs: add cer-63 agent history plan` ← this folder
