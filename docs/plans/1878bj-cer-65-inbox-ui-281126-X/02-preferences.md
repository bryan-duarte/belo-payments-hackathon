# User Preferences & Decisions

## 👤 Configuration Preferences

- **Context Level**: Superficial
- **Participation Level**: Bryan picks the approach, the agent picks the details
- **Detail Level**: Neutral

## 💬 Q&A and Rationale

### 🏷️ Realtime transport

**Q:** Blinka used AppSync. What do we use on Next.js + Python?
**A:** Option A, SSE backed by Postgres `LISTEN/NOTIFY`.
**Decision:** Keep the SSE routes of CER-60. Add a `PostgresNotifyBackend` behind the existing `RealtimeBackend` Protocol, selected with `BELO_REALTIME__BACKEND=postgres` (the default). Tests and quick local runs can use `memory`.
**Rejected:** Redis pub/sub adds a service to deploy. A hosted realtime service (Ably, Pusher, Supabase Realtime) adds a vendor and a second auth path. WebSockets add a bidirectional protocol we do not need; commands go over plain HTTP.

### 🏷️ Inbox content

**Q:** What is in the inbox?
**A:** Agent runs, approvals and suggestions, Blinka style, with a thread view.
**Decision:** One list with three kinds. A run opens its thread: instruction, plan, tool calls, decision, steer messages, stop, summary. An approval opens the operation with Approve / Reject. A suggestion comes from CER-61; this issue ships the item kind and an empty source that 61 fills.

### 🏷️ Human control

**Q:** How does the user stop or steer the agent?
**A:** Stop and Steer buttons on a running thread.
**Decision:** Stop ends the run as `stopped` and keeps any payment that already started. Steer adds a message that the agent reads before its next model call. Both are logged as run events with the actor.
**Rejected:** Pausing and resuming a LangGraph interrupt needs a persistent resume flow and a new UI state. Stop + start a new run covers the demo.

### 🏷️ Judges access

**Q:** How do judges get in?
**A:** An `@nickname` login with a banner, gated by an env flag.
**Decision:** `BELO_DEMO__OPEN_SIGNUP=true` enables `POST /auth/nickname`. Each nickname gets its own user and a freshly seeded simulated bank. The banner says this is a shortcut for judges, not how Belo would authenticate.
**Rejected:** Sharing one demo user mixes every judge's runs. Magic links need email delivery.

### 🏷️ Decisions taken by the agent (not asked)

- **Notify by id.** The notification carries only the `realtime_events.id`, because of the 8000-byte cap. Rows older than one day are pruned at start-up.
- **One LISTEN connection per process** on one Postgres channel (`belo_realtime`). The app channel (`run:…`, `inbox:…`) lives in the row, so the number of SSE channels is not limited by Postgres.
- **Control over realtime.** Stop and steer go through `control:run:{id}`, so they reach the process that owns the run without sticky sessions.
- **New run status `stopped`.** A stopped run is neither completed nor failed.
- **Nickname rules.** 3 to 20 characters, lowercase letters, digits and `_`. The user's email becomes `<nickname>@judges.belo.demo` so the existing email login and `CurrentUser` keep working.
- **Seeding moves into `belo_gateway`.** `open_demo_bank(owner_id)` is the single source for the demo balances. `scripts/seed_demo_bank.py` calls it too, so a judge and the demo user start with the same bank.
- **Inbox is the new home.** `/` redirects to `/inbox`. The Runs, Approvals and Rules pages stay.
