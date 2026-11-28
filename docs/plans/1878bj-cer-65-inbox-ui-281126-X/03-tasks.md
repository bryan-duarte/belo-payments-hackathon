# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI for every dependency and migration: `uv add`, `uv run alembic -n product revision --autogenerate`, `pnpm --filter belo-agent-frontend add`. See [the CER-60 rule](../1878bj-cer-60-basic-monorepo-base-271126-X/01-proposal.md#rule-native-cli-first-mandatory).

### [Realtime on Postgres](04-implementation/01-realtime-postgres/spec.md)
- [ ] Add `RealtimeSettings` and the `realtime_events` model
- [ ] Generate the migration (also adds `users.nickname`)
- [ ] Write `PostgresNotifyBackend` with its LISTEN loop and pruning
- [ ] Select the backend in `container.py` and start / stop it in the lifespan
- [ ] **Commit.** `feat(realtime): add postgres listen/notify backend` ← after steps 1-4

### [Run control](04-implementation/02-run-control/spec.md)
- [ ] Add `stopped` status and the `run_stopped`, `steer_requested`, `steer_applied` events
- [ ] Write `SteeringMailbox` and `SteeringMiddleware`
- [ ] Write `RunControl` (control channel listener inside the runner)
- [ ] Add `stop_run` and `steer_run` to the service, client and router
- [ ] Publish run status changes on `agent:{owner_id}`
- [ ] **Commit.** `feat(agent): stop and steer running agents` ← after steps 1-5

### [Judges access](04-implementation/03-demo-access/spec.md)
- [ ] Add `nickname` to users, `ensure_nickname_user` to auth
- [ ] Move the demo bank seed into `belo_gateway.open_demo_bank`
- [ ] Write `modules/demo_access` and `POST /auth/nickname`, `GET /auth/config`
- [ ] **Commit.** `feat(auth): nickname sign-up for judges behind open_signup` ← after steps 1-3

### [Inbox API](04-implementation/04-inbox-api/spec.md)
- [ ] Write the inbox contracts and `InboxService.list_items`
- [ ] Add the `SuggestionSource` Protocol with an empty default
- [ ] Add `GET /inbox` and `GET /inbox/events`
- [ ] **Commit.** `feat(inbox): merged inbox of runs, approvals and suggestions` ← after steps 1-3

### [Inbox UI](04-implementation/05-inbox-ui/spec.md)
- [ ] Add types, api calls and `useInboxStream`
- [ ] Write the inbox page: metrics, filters, list
- [ ] Write the thread view with Stop and Steer
- [ ] Write the nickname login and the judges banner
- [ ] **Commit.** `feat(console): agent inbox with thread view, stop and steer` ← after steps 1-4

### Post-Implementation Quality Gate
- [ ] Bug sweep and polish over the changed files.
- [ ] **Commit the gate's changes.**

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
