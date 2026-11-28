# Webhooks backend

## Files

| File | Status | Purpose |
|---|---|---|
| `backend/contracts/webhooks.py` | NEW | `WebhookCreate`, `WebhookUpdate`, `Webhook`, `WebhookWithSecret`, `WebhookDelivery`, `DeliveryStatus`, `WebhookFormat` |
| `backend/core/config.py` | MOD | `WebhookSettings` (`BELO_WEBHOOKS__*`) |
| `backend/modules/webhooks/models.py` | NEW | `WebhookRow`, `WebhookDeliveryRow` (outbox) |
| `backend/modules/webhooks/signing.py` | NEW | `new_secret`, `sign`, `verify` |
| `backend/modules/webhooks/formatting.py` | NEW | URL validation, Slack detection, body rendering, event labels |
| `backend/modules/webhooks/repository.py` | NEW | CRUD, `enqueue`, `claim_due`, `mark_*`, `deliveries` |
| `backend/modules/webhooks/service.py` | NEW | `WebhooksService` |
| `backend/clients/webhooks.py` | NEW | `WebhooksClient` facade |
| `backend/api/routers/webhooks.py` | NEW | HTTP endpoints |
| `backend/alembic/versions/product/973bd10b475a_*.py` | NEW | Migration |
| `backend/tests/test_webhooks.py` | NEW | 17 tests |

## API

| Method | Path | Result |
|---|---|---|
| GET | `/webhooks/event-types` | Event types with labels |
| GET | `/webhooks` | The user's endpoints (no secret) |
| POST | `/webhooks` | 201, endpoint with secret |
| PATCH | `/webhooks/{id}` | Change URL, events, name or `active` |
| DELETE | `/webhooks/{id}` | 204, deletes its deliveries too |
| POST | `/webhooks/{id}/rotate-secret` | Endpoint with the new secret |
| POST | `/webhooks/{id}/test` | 202, queued `webhook.test` delivery |
| GET | `/webhooks/{id}/deliveries` | Last 50 deliveries, newest first |

Invalid URL → 422 with a reason. Unknown or foreign endpoint → 404.

## Generic body

```json
{
  "delivery_id": "…",
  "event_id": "…",
  "type": "operation.blocked",
  "occurred_at": "2026-11-28T17:40:14Z",
  "owner_id": "…",
  "subject_id": "…",
  "summary": "Blocked 500.00 USD to Netflix: over the 200.00 USD cap per payment.",
  "data": { "...": "the event payload" }
}
```

Receivers should dedupe on `event_id` (also in `X-Belo-Event-Id`).

## Verify a signature (receiver side)

```python
import hashlib, hmac
t, v1 = (part.split("=", 1)[1] for part in header.split(","))
expected = hmac.new(secret.encode(), f"{t}.".encode() + raw_body, hashlib.sha256).hexdigest()
assert hmac.compare_digest(expected, v1)
```

## Dispatcher

- Started in the app lifespan on `ExecutionRegistry`, cancelled on shutdown.
- Wakes on enqueue or every `POLL_INTERVAL_S` (2 s).
- `claim_due` bumps `attempts` and pushes `next_attempt_at` by `REQUEST_TIMEOUT_S + 30 s` in the same transaction, so a crash mid-send is retried after the lease and two replicas never send the same row at once.
