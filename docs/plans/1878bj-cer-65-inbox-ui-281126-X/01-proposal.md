# Belo Agent: Inbox UI, Stop and Steer, Nickname Login (CER-65)

> "An agent you can't interrupt is just a very confident cron job."

## Overview

**Request**: Build an inbox UI like the Blinka hackathon one. The user opens a thread per agent run and audits every message and action. The user can stop a running agent or steer it to another path. The UI is open for the judges: they pick an `@nickname` and get their own account, behind an env switch that only Bryan controls.

**Created**: 2026-11-28

**Linear**: CER-65 · branch `1878bj/cer-65-stuning-ui-use-ui`

**Approach**: Option A from the options doc. SSE from FastAPI, backed by a Postgres `LISTEN/NOTIFY` realtime backend. Blinka used AppSync; this is the same idea on our stack (Next.js + Python + Postgres), with no extra service.

## What

1. **Realtime on Postgres.** A `PostgresNotifyBackend` implements the existing `RealtimeBackend` Protocol. Publishing writes the event to a `realtime_events` table and sends `pg_notify` in the same transaction. Every API process keeps one `LISTEN` connection and fans events out to its local SSE subscribers. The in-memory backend stays for tests and local runs.
2. **Run control.** `POST /agent/runs/{id}/stop` and `POST /agent/runs/{id}/steer`. Both travel as control events on the realtime channel `control:run:{id}`, so the process that owns the run reacts, even with several API processes. Stop cancels the run task and ends it as `stopped`. Steer passes the guardrails, then a middleware injects the message before the next model call. Every stop and steer is written to the run's event log, so the audit trail shows who changed the course and when.
3. **Inbox.** `GET /inbox` merges runs, pending approvals and suggestions into one list. `GET /inbox/events` is a per-user SSE stream that says "something changed". The console gets a three-pane inbox: list, thread, side panel with the decision and Stop / Steer.
4. **Judges login.** `POST /auth/nickname` creates or reopens the account of an `@nickname` and seeds its own simulated bank. It only works when `BELO_DEMO__OPEN_SIGNUP=true`. The login page shows a banner that explains the shortcut.

## Why

The challenge asks for human control and transparency. The run page of CER-60 only shows one run at a time and cannot interrupt it. The inbox makes every run, approval and suggestion visible in one place, and Stop / Steer gives the human the last word while the agent is still working.

Judges should not need a password or a call with us. A nickname login with an isolated bank lets each judge try a payment without seeing another judge's data.

## Impact

- New module `modules/inbox`, new module `modules/demo_access`.
- `modules/realtime` gains the Postgres backend. `modules/agent` gains run control (stop, steer middleware, control listener).
- `modules/auth` gains `nickname` users. `modules/belo_gateway` gains `open_demo_bank`, which the seed script now also uses.
- One product migration: `realtime_events` table, `users.nickname` column.
- Frontend: new `/inbox` route (the new home), thread view, Stop / Steer, nickname login with banner.

## Flow

```mermaid
flowchart LR
  subgraph API process A
    R[Agent runner] -->|publish| PB[PostgresNotifyBackend]
    L1[LISTEN loop] --> Q1[local queues]
    Q1 --> S1[SSE /inbox/events · /runs/id/events]
  end
  subgraph API process B
    ST[POST /stop · /steer] -->|publish control:run:id| PB2[PostgresNotifyBackend]
    L2[LISTEN loop]
  end
  PB -->|INSERT realtime_events + pg_notify| PG[(Postgres)]
  PB2 --> PG
  PG -->|NOTIFY id| L1
  PG -->|NOTIFY id| L2
  L1 -->|control event| R
```

## Layer map

```text
backend/
├── modules/realtime/postgres_backend.py   LISTEN/NOTIFY backend + realtime_events table
├── modules/agent/control.py               RunControl: stop / steer through control:run:{id}
├── modules/agent/steering.py              SteeringMailbox + SteeringMiddleware (before_model)
├── modules/inbox/                         merges runs, approvals, suggestions; inbox channels
├── modules/demo_access/                   nickname sign-up, gated by BELO_DEMO__OPEN_SIGNUP
└── api/routers/{inbox,auth,agent}.py      /inbox, /inbox/events, /auth/nickname, /auth/config, stop, steer
frontend/src/
├── app/(console)/inbox/page.tsx           three-pane inbox
├── components/inbox/*                     list, thread, metrics, run controls
└── app/login/page.tsx                     nickname tab + judges banner
```

## Watch out

> [!WARNING]
> `pg_notify` payloads are capped at 8000 bytes. Notify only the row id and read the event from `realtime_events`. Never put the event body in the notification.

> [!WARNING]
> Stop must not cut a payment in half. `PaymentsService` already wraps decide-and-pay in `asyncio.shield`, so a cancelled run lets the payment finish and records it. Keep that guarantee; do not cancel inside the shield.

> [!WARNING]
> Steer text is user input that reaches the model. Run it through the guardrails like an instruction, and wrap it in `<steer>` tags the same way the instruction is wrapped.

> [!WARNING]
> Open sign-up is off by default. Anyone who knows a nickname can open that account, which is fine for a judged demo with simulated money, and the banner says so. Never turn it on with a real Belo backend.

> [!NOTE]
> Other CER issues land before this one (merge order 64, 62, 66, 63, 61, 65). Rebase the migration's `down_revision` onto the last head before merging. The domain event bus from the foundation branch can publish to the inbox channels with no change here.
