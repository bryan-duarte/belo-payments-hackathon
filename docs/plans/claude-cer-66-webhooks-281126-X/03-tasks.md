# Implementation Tasks

## Task Breakdown

### [Webhooks backend](04-implementation/01-webhooks-backend/spec.md)
- [x] Add `contracts/webhooks.py` and `WebhookSettings`
- [x] Add `webhooks` and `webhook_deliveries` tables and the Alembic migration (on `bb237deca4e2`)
- [x] Write signing, URL validation and Slack/generic rendering
- [x] Write `WebhooksRepository` (CRUD, enqueue, lease claim, results)
- [x] Write `WebhooksService` (bus handler, dispatcher, retries, test send)
- [x] Wire `WebhooksClient` in `container.py` and the dispatcher in `api/app.py`
- [x] Add the `/webhooks` router and error mapping
- [x] Tests: signing, routing, idempotency, retries, give-up, Slack body, test send, ownership, URL safety
- [x] **Commit.** `feat(webhooks): deliver signed domain events from an outbox with retries`

### [Webhooks console](04-implementation/02-webhooks-console/spec.md)
- [x] Add types and API calls
- [x] Add the Webhooks page and nav item
- [x] **Commit.** `feat(console): add webhooks page with test send and delivery log`

### Before merge
- [ ] Rebase `down_revision` of `973bd10b475a` onto the product head at merge time (merge order 64, 62, 66, 63, 61, 65)
