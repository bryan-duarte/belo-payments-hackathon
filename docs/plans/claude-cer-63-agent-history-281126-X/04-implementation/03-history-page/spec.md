# History page

| | |
|---|---|
| **What changes** | The console gets a History page with a "Chain verified" badge. |
| **Who notices** | The user and the judges. |
| **Files** | 2 new · 3 edited · 0 deleted |
| **Depends on** | [Audit module](../02-audit-module/spec.md) |

## Proposed

- Nav item **History** (`/history`).
- `ChainBadge` calls `GET /audit/verify` and shows "Chain verified", "Chain empty" or "Chain broken at record #N", with the record count, head hash and events still waiting.
- The list shows each record (event label, summary, time, `#seq`). Opening one shows `prev → hash` and the payload plus evidence JSON.
- "Verify again" re-runs both calls.

## Files

| File | Change |
|---|---|
| `frontend/src/app/(console)/history/page.tsx` | `NEW` |
| `frontend/src/components/history/ChainBadge.tsx` | `NEW` |
| `frontend/src/components/console/ConsoleShell.tsx` | `EDIT` |
| `frontend/src/lib/api.ts`, `frontend/src/lib/types.ts` | `EDIT` |

> [!NOTE]
> CER-65 (Inbox UI) may fold this page into the inbox. The badge component stays reusable.
