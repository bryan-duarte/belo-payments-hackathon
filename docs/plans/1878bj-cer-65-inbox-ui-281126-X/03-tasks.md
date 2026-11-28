# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI for every dependency and migration: `uv add`, `uv run alembic -n product revision --autogenerate`, `pnpm --filter belo-agent-frontend add`. See [the CER-60 rule](../1878bj-cer-60-basic-monorepo-base-271126-X/01-proposal.md#rule-native-cli-first-mandatory).

### [Realtime on Postgres](04-implementation/01-realtime-postgres/spec.md)
- [x] Add `RealtimeSettings` and the `realtime_events` model
- [x] Generate the migration (also adds `users.nickname`)
- [x] Write `PostgresNotifyBackend` with its LISTEN loop and pruning
- [x] Select the backend in `container.py` and start / stop it in the lifespan
- [x] **Commit.** `feat(realtime): add postgres listen/notify backend` ← after steps 1-4

### [Run control](04-implementation/02-run-control/spec.md)
- [x] Add `stopped` status and the `run_stopped`, `steer_requested`, `steer_applied` events
- [x] Write `SteeringMailbox` and `SteeringMiddleware`
- [x] Write `RunControl` (control channel listener inside the runner)
- [x] Add `stop_run` and `steer_run` to the service, client and router
- [x] Publish run status changes on `agent:{owner_id}`
- [x] **Commit.** `feat(agent): stop and steer running agents` ← after steps 1-5

### [Judges access](04-implementation/03-demo-access/spec.md)
- [x] Add `nickname` to users, `ensure_nickname_user` to auth
- [x] Move the demo bank seed into `belo_gateway.open_demo_bank`
- [x] Write `modules/demo_access` and `POST /auth/nickname`, `GET /auth/config`
- [x] **Commit.** `feat(auth): nickname sign-up for judges behind open_signup` ← after steps 1-3

### [Inbox API](04-implementation/04-inbox-api/spec.md)
- [x] Write the inbox contracts and `InboxService.list_items`
- [x] Add the `SuggestionSource` Protocol with an empty default
- [x] Add `GET /inbox` and `GET /inbox/events`
- [x] **Commit.** `feat(inbox): merged inbox of runs, approvals and suggestions` ← after steps 1-3

### [Inbox UI](04-implementation/05-inbox-ui/spec.md)
- [x] Add types, api calls and `useInboxStream`
- [x] Write the inbox page: metrics, filters, list
- [x] Write the thread view with Stop and Steer
- [x] Write the nickname login and the judges banner
- [x] **Commit.** `feat(console): agent inbox with thread view, stop and steer` ← after steps 1-4

### Post-Implementation Quality Gate
- [x] Bug sweep and polish over the changed files.
- [x] **Commit the gate's changes.**

## Task Order

```mermaid
flowchart LR
  M1[01 Realtime on Postgres] --> M2[02 Run control]
  M1 --> M4[04 Inbox API]
  M2 --> M4
  M3[03 Judges access] --> M5[05 Inbox UI]
  M4 --> M5
  M5 --> QG[Quality gate]
```

Run control uses the realtime control channel, so it comes after module 01. Judges access is independent and can be built in parallel.

## Implementation notes (2026-11-28)

Built on branch `claude/project-thread-etm95w`, rebased on `main` after the Wave 0 foundation (PR #2: event bus + seeded transactions) merged.

Deviations from the plan, and why:
- **The inbox stream reuses the event bus channel.** The foundation already publishes every `DomainEvent` on `inbox:{owner_id}`, so `/inbox/events` follows that channel (through `EventsClient.follow_inbox`) instead of a separate `agent:{owner_id}` channel. Run control adds `DomainEventType.RUN_STOPPED`.
- **The seed stays in `scripts/seed_demo_bank.py`.** The foundation added 60 days of history there, so moving it into `belo_gateway` would have rewritten fresh code. `container.py` injects `seed_bank_for` into `DemoAccessService` instead. A judge gets the same balances and history as the demo user.
- **Stop waits for the payment lock.** The payment lock moved from `BeloAgentTools` to `RunState`; the control listener takes it before it cancels the run, so a stop never lands inside `request_payment`.
- **Approvals show while the run is still live.** The thread reads the operation from the `operation` event, because `run.operation` is only set when the run finishes.
- **Out-of-scope fix:** `llm_gateway` passed `temperature=0`, which `claude-sonnet-5-5` rejects. Every real agent run failed on it, so it is removed in its own commit.
- **Quality gate:** done as a self-review in this thread (no subagents). The fixes were the live-operation fallback above, an exact-match fix in the UI check script and pluralization in the inbox caption.

Verified live with Postgres (docker compose), `BELO_REALTIME__BACKEND=postgres` and `BELO_DEMO__OPEN_SIGNUP=true`. The agent used a slow scripted model, since there was no Anthropic key: nickname login → start a run → steer it → approval while running → approve (USD 300 → 220) → start another run → stop it. Screenshots are in [images/](images/).

Known limits: a steer that arrives after the agent's last model call is logged as requested but never applied. `/inbox` lists the latest 50 runs.
