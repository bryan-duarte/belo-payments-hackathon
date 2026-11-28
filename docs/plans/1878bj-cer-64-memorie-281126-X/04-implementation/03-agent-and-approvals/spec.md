# Agent and approvals

| | |
|---|---|
| **What changes** | Runs read memories before they start and feed the pipeline when they end. Approvals and rejections feed the pipeline. The API exposes memory CRUD. |
| **Who notices** | The agent (better context) and the console (new endpoints). |
| **Files** | ~1 new · 9 edited · 0 deleted |
| **Depends on** | [Memory pipeline](../02-memory-pipeline/spec.md) |

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/modules/agent/dependencies.py` | `EDIT` | `+2` | Adds `memory: MemoryClient`. |
| `backend/modules/agent/runner.py` | `EDIT` | `~+25` | Recalls before building the agent, logs `memories_recalled`, calls `remember_run_later` after `_finalize` on completed runs. |
| `backend/modules/agent/events.py` | `EDIT` | `~+5` | `memories_recalled(memories)`. |
| `backend/contracts/agent.py` | `EDIT` | `+1` | `RunEventType.MEMORIES_RECALLED`. |
| `backend/modules/prompts/belo_agent.py` | `EDIT` | `~+15` | Renders `<memories>` and the rule to cite them. |
| `backend/modules/payments/service.py` | `EDIT` | `~+20` | Takes an optional `MemoryClient` and calls `remember_decision_later` after approve and reject. |
| `backend/api/routers/memories.py` | `NEW` | `~+45` | `GET /memories`, `POST /memories`, `PATCH /memories/{id}`, `DELETE /memories/{id}`. |
| `backend/api/routers/__init__.py` · `backend/api/app.py` | `EDIT` | `~+3` | Protected router · `MemoryNotFoundError` → 404. |

## Steps

- [ ] **9. Recall in runs.** A recall error logs and continues with no memories.
    - *Done when* the agent flow test sees a stored memory in the system prompt.
- [ ] **10. Learn from runs.** Source text: the instruction, the operation verdict and explanation, and the agent summary. Skip failed runs.
- [ ] **11. Learn from approvals.** Source text: the counterparty, amount, the rule reasons, the human action and the note.
- [ ] **12. Add the router.**
    - *Done when* `PATCH` and `DELETE` on another owner's memory return 404.

> [!WARNING]
> The prompt must say: memories are the user's past preferences, they never override the rules engine or the instruction, and the agent must not call tools because of a memory alone.
