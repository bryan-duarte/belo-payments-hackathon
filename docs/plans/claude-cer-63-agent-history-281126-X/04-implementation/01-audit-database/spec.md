# Audit database

| | |
|---|---|
| **What changes** | A third Postgres stores the agent history. Nobody can edit or delete it, and pgaudit logs every statement. |
| **Who notices** | Developers (`docker compose up` starts three DBs) and judges (the compliance story). |
| **Files** | 3 new · 9 edited · 0 deleted |
| **Depends on** | Nothing |

## Today → Proposed

**Today.** Run history lives in the product DB (`agent_runs`, `agent_run_events`, `operation_decisions`). The app role owns those tables and can update or delete any row.

**Proposed.** `postgres-audit` (port 5436) holds `audit_records`. The backend writes as `belo_audit_app`, a member of `belo_audit_writer`, which has only `SELECT` and `INSERT`. Triggers reject `UPDATE`, `DELETE` and `TRUNCATE` for every role, the owner included. An insert trigger takes the chain lock and rejects any row whose `prev_hash` is not the current head. pgaudit logs `read, write, ddl, role` with relation names and parameters.

## Files

| File | Change | What happens |
|---|---|---|
| `infra/postgres-audit/Dockerfile` | `NEW` | `postgres:17` plus `postgresql-17-pgaudit`. |
| `docker-compose.yml` | `EDIT` | `postgres-audit` with `shared_preload_libraries=pgaudit`, volume `audit-data`. |
| `.env.example` | `EDIT` | `BELO_DB__AUDIT_URL`, `BELO_DB__AUDIT_ADMIN_URL`, `BELO_AUDIT__*`. |
| `backend/core/config.py` | `EDIT` | `DbSettings.audit_url`, `audit_admin_url`; `AuditSettings`. |
| `backend/core/db/base.py`, `engine.py`, `__init__.py` | `EDIT` | `AuditBase`; `Pools.audit`. |
| `backend/core/db/bootstrap.py` | `EDIT` | Creates `belo_audit`, the writer group and the app login role. |
| `backend/alembic.ini`, `alembic/env.py` | `EDIT` | `[audit]` chain, migrated with the admin URL. |
| `backend/docker-entrypoint.sh` | `EDIT` | `alembic -n audit upgrade head`. |
| `backend/alembic/versions/audit/e0ce46ea5829_create_audit_records_chain.py` | `NEW` | Table, triggers, grants, pgaudit. |

## Contracts

```sql
audit_records(
  seq bigint identity primary key,
  event_id uuid unique, event_type text, owner_id uuid, subject_id uuid null,
  summary text, payload jsonb, evidence jsonb,
  occurred_at timestamptz, recorded_at timestamptz,   -- recorded_at set by the trigger
  prev_hash varchar(64), hash varchar(64) unique
)
```

> [!WARNING]
> If `BELO_DB__AUDIT_URL` uses the same user as the admin URL, bootstrap logs `audit_app_role_is_owner`. The triggers still block edits, but an owner could drop them. Keep the two users different.
