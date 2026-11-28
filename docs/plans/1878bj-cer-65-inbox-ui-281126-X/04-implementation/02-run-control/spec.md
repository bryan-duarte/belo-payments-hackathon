# Run control: Stop and Steer

| | |
|---|---|
| **What changes** | A user can stop a running agent or send it a steering message. |
| **Who notices** | The user and the judges, in the inbox thread. |
| **Files** | ~2 new · ~8 edited |
| **Depends on** | [Realtime on Postgres](../01-realtime-postgres/spec.md) |

## Today → Proposed

**Today.** A run goes until it finishes, fails or hits a limit. The user can only watch.

**Proposed.**

- `POST /agent/runs/{id}/stop {reason?}` → `202`. Publishes `{"action":"stop"}` on `control:run:{id}`.
- `POST /agent/runs/{id}/steer {message}` → `202`. Runs the guardrails, records `steer_requested`, publishes `{"action":"steer"}`.
- Both return `409` when the run is not `queued` or `running`.
- The runner subscribes to `control:run:{id}` while it runs. Stop cancels the run task; the runner records `run_stopped` and finishes the run as `stopped`. Steer goes into a `SteeringMailbox`; `SteeringMiddleware.before_model` drains it and appends `<steer>…</steer>` human messages, and records `steer_applied`.
- Every run status change is also published as `run_updated` on `agent:{owner_id}` for the inbox.

## Steps

- [ ] **1. Contracts.** `RunStatus.STOPPED`, `RunEventType.RUN_STOPPED | STEER_REQUESTED | STEER_APPLIED`, `SteerRunRequest`, `StopRunRequest`.
- [ ] **2. Steering.** *Done when* a scripted model sees the steer text in the messages of its second call.
- [ ] **3. Control.** *Done when* a stop published on the control channel ends a scripted run as `stopped` with a `run_stopped` event.
- [ ] **4. API.** *Done when* stopping a finished run returns `409`.

> [!WARNING]
> Never cancel inside the payment shield. A stop that arrives during `request_payment` lets the payment finish; the operation is recorded and the run ends `stopped` with the operation attached.
