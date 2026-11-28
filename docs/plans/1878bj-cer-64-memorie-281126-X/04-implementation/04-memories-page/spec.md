# Memories page

| | |
|---|---|
| **What changes** | The console gets a "Memory" page that lists what the agent remembers, and the run timeline shows which memories a run used. |
| **Who notices** | The console user and the judges. |
| **Files** | ~1 new · 4 edited · 0 deleted |
| **Depends on** | [Agent and approvals](../03-agent-and-approvals/spec.md) |

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `frontend/src/lib/types.ts` · `frontend/src/lib/api.ts` | `EDIT` | `~+40` | `MemoryRecord`, `MemoryKind`, `MemorySource` · `memories`, `createMemory`, `updateMemory`, `deleteMemory`. |
| `frontend/src/app/(console)/memories/page.tsx` | `NEW` | `~+220` | List grouped by kind, inline edit, on/off toggle, delete, and an "Add a memory" form. Each card shows its source and date. |
| `frontend/src/components/console/ConsoleShell.tsx` | `EDIT` | `+1` | Nav item "Memory". |
| `frontend/src/components/runs/StepTimeline.tsx` | `EDIT` | `~+15` | Renders `memories_recalled`. |

## Steps

- [ ] **13. Add the API calls and types.** `PATCH` and `DELETE` join `send`.
- [ ] **14. Write the page.** Reuse the console style constants. Empty state: "Nothing yet. The agent learns from your approvals, rejections and instructions, or you can add a memory."
    - *Done when* `pnpm check` passes and the page works against the local backend.
- [ ] **15. Show recalled memories in the timeline.**
