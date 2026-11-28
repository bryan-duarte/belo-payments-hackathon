# Outgoing Webhooks with a Slack Preset (CER-66)

## Overview

**Request**: Let the user send agent notifications to any alert system, such as Slack. The user picks which events they want and the URL that receives them.

**Created**: 2026-11-28

**Linear**: CER-66 · approach A (built-in webhooks + Slack preset), chosen by Bryan in [the options doc](https://claude.ai/artifact/T4nBzqADzjAmRnDrFDWnrH)

## What

1. **Endpoints.** A user registers one or more webhook URLs. Each endpoint has a list of event types, an optional name, an active flag and a signing secret. The secret is shown once, on create and on rotate.
2. **Subscriber.** `modules/webhooks` subscribes to the Wave 0 event bus as `webhooks` with no type filter. For each event it finds the owner's active endpoints that want that type and writes one outbox row per endpoint. It never calls a URL inside the handler.
3. **Outbox and dispatcher.** `webhook_deliveries` is the outbox, unique per `(webhook_id, event_id)` so a replayed event is sent once. A dispatcher task claims due rows with `FOR UPDATE SKIP LOCKED` and a lease, sends them, and records the result. A failed send is retried 3 times (10 s, 60 s, 300 s), then marked `failed`.
4. **Signing.** Every request carries `X-Belo-Signature: t=<unix>,v1=<hex>`, the HMAC-SHA256 of `<unix>.<raw body>` with the endpoint secret, plus `X-Belo-Event`, `X-Belo-Event-Id` and `X-Belo-Delivery`.
5. **Slack preset.** A `https://hooks.slack.com/services/...` URL is detected on save and gets a Slack Block Kit message instead of the generic JSON.
6. **Console.** A Webhooks page lists endpoints, adds one with an event picker, sends a test, pauses, rotates the secret, deletes, and shows the delivery log.

## Why

The challenge asks for human control and transparency. Alerts let the user react to a blocked or pending payment without watching the console, and the delivery log is evidence of what the system told them and when. Building it in avoids a vendor account (Svix) and still covers Slack and any generic receiver.

## Impact

- New module `webhooks` (`contracts`, `clients`, `modules`, `api/routers`), plus one product migration on top of `95fad43aa785`.
- `container.py` subscribes the module to the bus. `api/app.py` starts the dispatcher on the `ExecutionRegistry` so shutdown cancels it.
- New settings area `BELO_WEBHOOKS__*`. `ALLOW_INSECURE_URLS=true` permits `http` and local hosts for development.
- Frontend: a `/webhooks` page and a nav item.

## Flow

```mermaid
flowchart LR
  P[payments / agent / policy] -->|DomainEvent| BUS[EventsClient]
  BUS -->|handle_event| H[webhooks subscriber]
  H -->|INSERT ... ON CONFLICT DO NOTHING| O[(webhook_deliveries)]
  H -.wake.-> D[dispatcher task]
  D -->|claim due rows, SKIP LOCKED| O
  D -->|signed POST| R[Slack or any URL]
  R -->|2xx| OK[succeeded]
  R -->|error| RT{attempts < 4?}
  RT -->|yes| O
  RT -->|no| F[failed]
```

## Rules

- Handlers only write outbox rows (Wave 0 rule). Sending happens in the dispatcher.
- URLs must be `https` and resolve to a public host by name or literal. Private, loopback and link-local IP literals and `localhost` are rejected unless `ALLOW_INSECURE_URLS` is on. Redirects are not followed.
- The secret is stored in the product DB because HMAC needs it. It is returned only on create and rotate; list responses carry a hint (`whsec_...abcd`).

## Out of scope

- DNS-level SSRF protection (a public name that resolves to a private IP).
- Auto-disabling an endpoint after repeated failures.
- Manual replay of a failed delivery from the console.
