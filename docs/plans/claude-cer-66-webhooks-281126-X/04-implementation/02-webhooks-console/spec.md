# Webhooks console

## Files

| File | Status | Purpose |
|---|---|---|
| `frontend/src/app/(console)/webhooks/page.tsx` | NEW | Webhooks page |
| `frontend/src/lib/types.ts` | MOD | Webhook types |
| `frontend/src/lib/api.ts` | MOD | Webhook calls, `PATCH` support |
| `frontend/src/components/console/ConsoleShell.tsx` | MOD | "Webhooks" nav item |

## Page

- One card per endpoint: format tag (Slack or JSON), Active or Paused, URL, chosen events, secret hint.
- Actions: Send test (opens the log and refreshes it for a few seconds), Deliveries, Pause/Resume, Rotate secret, Delete (two-step, no browser dialog).
- Delivery log: Delivered, Retrying, Queued or Failed spelled out, event type, time, attempts, last response code, error, next try.
- Add form: URL, optional name, event checkboxes (pending approval and blocked preselected). The secret appears once in a notice with a Copy button.
- Follows `DESIGN.md`: ink only, pills for tags and buttons, states in words.
