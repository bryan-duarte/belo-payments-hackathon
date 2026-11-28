# Inbox API

| | |
|---|---|
| **What changes** | One endpoint lists everything that needs the user's eyes, one stream says when it changes. |
| **Who notices** | The console. |
| **Files** | ~5 new · ~3 edited |
| **Depends on** | [Run control](../02-run-control/spec.md) |

## Proposed

`GET /inbox` returns `InboxView`:

```json
{
  "items": [
    {"kind": "approval", "id": "<operation id>", "run_id": "...", "title": "80.00 USD to Netflix",
     "subtitle": "Over your 50 USD auto-approve limit", "status": "pending_approval",
     "needs_you": true, "amount": {"amount": "80.00", "currency": "USD"}, "at": "..."},
    {"kind": "run", "id": "<run id>", "title": "Pay 80 USD to Netflix", "status": "running", "needs_you": false, ...},
    {"kind": "suggestion", ...}
  ],
  "counts": {"needs_you": 1, "running": 1, "suggestions": 0, "total": 2}
}
```

`GET /inbox/events` streams `event: inbox_changed` frames with `{"source": "run" | "approval" | "suggestion", "id": "..."}`. It merges the channels `agent:{owner}`, `approvals:{owner}` and `suggestions:{owner}`, and sends a `: keep-alive` comment every 15 s.

`SuggestionSource` is a Protocol (`list_open(owner_id) -> list[InboxItem]`). The default `NoSuggestions` returns `[]`. CER-61 replaces it in `container.py` and publishes on `suggestions:{owner}`.

## Steps

- [ ] **1. Contracts and service.** *Done when* a run with a pending operation shows up as one approval item that needs the user and one run item.
- [ ] **2. Stream.** *Done when* starting a run sends an `inbox_changed` frame to an open stream.
