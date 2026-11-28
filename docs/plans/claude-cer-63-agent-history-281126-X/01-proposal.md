# Agent history: tamper-evident audit database (CER-63)

## Overview

**Request**: Keep the history of the agent in a separate database with strict compliance settings, in the spirit of the Blinka audit setup.

**Created**: 2026-11-28

**Linear**: CER-63 · branch `claude/project-thread-8d2cuf` · approach **A** (third append-only audit Postgres with a hash chain and pgaudit), chosen by Bryan in the [options doc](https://claude.ai/artifact/T4nBzqADzjAmRnDrFDWnrH).

## What

1. **A third Postgres, `postgres-audit`.** Postgres 17 with the `pgaudit` extension preloaded. pgaudit logs every write, DDL and role change made on that server.
2. **One table, `audit_records`, that only grows.** The backend connects as `belo_audit_app`, a role with `SELECT` and `INSERT` only. Triggers reject `UPDATE`, `DELETE` and `TRUNCATE` for every role, the owner included.
3. **A hash chain.** Each record stores `prev_hash` and `hash = sha256(prev_hash + canonical JSON of the record)`. An insert trigger rejects any row whose `prev_hash` is not the current head, so the chain can never fork.
4. **Wave 0 event bus → outbox → audit DB.** `audit` subscribes to every domain event. The handler only inserts the event into `audit_outbox` in the product DB and wakes the relay. A background relay moves outbox rows to the audit DB in order, idempotently, and survives restarts.
5. **Enriched records.** The relay attaches the full evidence to each event: an operation event carries the operation with every decision (verdict, rule results, explanation, policy version); a finished run carries the run with its steps (tool calls, model calls, summary); a policy event carries the published policy.
6. **Verify endpoint and a badge.** `GET /audit/verify` walks the whole chain and recomputes every hash. `GET /audit/records` lists the owner's history. A new **History** page in the console shows the records and a "Chain verified" badge.

## Why

The challenge asks for transparency and human control. A judge should be able to see what the agent did, why, and that nobody rewrote it afterwards. Blinka got this from pgaudit plus CloudWatch, Firehose and a versioned S3 bucket, which needs AWS from day one. Option A gives the same story locally and on any Postgres host, and "Chain verified" can be shown live.

## Impact

- New module `modules/audit` (service, repository, ledger, hashing), client `clients/audit.py`, contracts `contracts/audit.py`, router `api/routers/audit.py`.
- New base `AuditBase` and a third Alembic chain `audit` (`alembic -n audit upgrade head`).
- New product migration for `audit_outbox` on head `bb237deca4e2`.
- New settings `BELO_DB__AUDIT_URL` (app role) and `BELO_DB__AUDIT_ADMIN_URL` (owner, for bootstrap and migrations), and `BELO_AUDIT__*` for the relay.
- `docker-compose.yml` gains `postgres-audit` (port 5436), built from `infra/postgres-audit/Dockerfile`.
- Emitters are untouched. Shared files touched: `container.py`, `api/app.py`, `api/routers/__init__.py`, `core/config.py`, `core/db/*`, `alembic/env.py`, `alembic.ini`, `docker-entrypoint.sh`, `.env.example`.

## Flow

```mermaid
flowchart LR
  P[payments / runner / policy] -->|publish| BUS[EventsClient]
  BUS -->|inbox:owner| RT[Realtime]
  BUS -->|audit handler: INSERT| OB[(product.audit_outbox)]
  OB -->|relay, FOR UPDATE SKIP LOCKED| REL[AuditRelay]
  REL -->|get_operation / get_run / policy.active| CL[clients]
  REL -->|INSERT as belo_audit_app| AR[(audit.audit_records<br/>prev_hash + hash)]
  AR -->|pgaudit| LOG[Postgres log]
  UI[History page] -->|GET /audit/records, /audit/verify| AR
```

## Rule: one writer order

The relay takes `pg_advisory_xact_lock` on the audit DB before it reads the head hash, and the insert trigger takes the same lock and checks `prev_hash`. Two replicas can relay at once and the chain stays linear: a loser retries on the next pass.

## Out of scope

- Off-site copy (option C, WORM export to S3) and a retention purge. Records are kept forever; `DELETE` is blocked for everyone.
- Shipping the pgaudit log anywhere. It stays in the container's Postgres log.
