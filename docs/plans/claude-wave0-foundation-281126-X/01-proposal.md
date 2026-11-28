# Wave 0: shared foundation for CER-61 to CER-66

## Overview

**Request**: Remove the coupling between the six roadmap issues so they can be built in parallel.

**Created**: 2026-11-28

**Linear**: CER-61, CER-62, CER-63, CER-64, CER-65, CER-66 (approaches chosen: option A for all six)

## What

1. **Domain event bus.** `contracts/events.py` defines `DomainEvent` and the `DomainEventType` catalog. `modules/events` (`EventBusService`, exposed as `EventsClient`) sends every event to the owner's realtime channel `inbox:{owner_id}`, then to each subscriber whose type filter matches.
2. **Emitters.** Payments publishes `operation.executed`, `operation.pending_approval`, `operation.blocked` and `operation.rejected`. The agent runner publishes `run.started`, `run.completed` and `run.failed`. Policy publishes `policy.updated`. `suggestion.created` is reserved for CER-61.
3. **Transaction history.** `sim_transfers` gains `direction` and `category`. Every seeded owner gets 60 days of deterministic history from `scripts/demo_history.py`: salary, rent, groceries, subscriptions, a Netflix charge billed twice in one day, and an unknown USD merchant (`QPX*DIGITAL SVCS 7781`, 189 USD) two days ago. Read it through `BeloBackend.list_transactions`, `AccountsClient.transactions` or `GET /accounts/transactions?days=30`.

## How each issue plugs in

| Issue | Uses |
|---|---|
| CER-61 Proactive actions | `AccountsClient.transactions` for the scan; publish `suggestion.created` |
| CER-62 Rules set | `AccountsClient.transactions` for risk signals (new counterparty, amount vs average, velocity) |
| CER-63 Agent history | `events.subscribe("audit", ...)` with no filter; write each event to the audit DB |
| CER-65 Inbox UI | Subscribe the browser to `inbox:{owner_id}`; each message has type `domain_event` and the `DomainEvent` JSON as payload |
| CER-66 Webhooks | `events.subscribe("webhooks", ...)`; enqueue to an outbox, never call the URL inside the handler |

## Rules for subscribers

- Register in `container.py` after the client is built: `events.subscribe(name, handler, types)`.
- Handlers run concurrently and a failure is logged, never raised to the publisher.
- Handlers must be quick. Anything slow, or that must survive a restart, goes into the subscriber's own outbox table.
- The bus is in-process. When CER-65 ships the Postgres LISTEN/NOTIFY realtime backend, inbox messages reach every replica; subscribers still run on the replica that published.
