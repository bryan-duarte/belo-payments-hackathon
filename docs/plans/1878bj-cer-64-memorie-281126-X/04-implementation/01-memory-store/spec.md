# Memory store

| | |
|---|---|
| **What changes** | The agent DB gets a `memories` table, and the memory module gets a repository and a ranking function. |
| **Who notices** | Nobody yet. The pipeline and the page build on this. |
| **Files** | ~4 new · 3 edited · 0 deleted |
| **Depends on** | CER-60 (agent DB with pgvector) |

## Today → Proposed

**Today.** `MemoryService.recall` returns `[]` and `remember_decision_later` does nothing. The agent DB holds only LangGraph checkpoints.

**Proposed.** `memories(id, owner_id, kind, text, counterparty, source, source_id, active, created_at, updated_at)` in the agent DB, plus a repository that lists, creates, updates, deletes and checks for duplicates.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/contracts/memory.py` | `EDIT` | `~+60` | `MemoryKind`, `MemorySource`, `MemoryRecord`, `MemoryCreate`, `MemoryUpdate`, `RunMemoryInput`. `MemoryPrecedent` gets `kind` and `counterparty`. |
| `backend/modules/memory/models.py` | `NEW` | `~+30` | `MemoryRow(AgentBase)`. |
| `backend/modules/memory/repository.py` | `NEW` | `~+110` | `MemoryRepository`. |
| `backend/modules/memory/recall.py` | `NEW` | `~+30` | `rank_for_instruction(memories, instruction, limit)`. |
| `backend/alembic/env.py` | `EDIT` | `~+6` | Imports `AGENT_MODEL_MODULES` before autogenerate. |
| `backend/alembic/versions/agent/<rev>_add_memories.py` | `NEW` (CLI) | `~+40` | Generated. |
| `backend/modules/memory/errors.py` | `EDIT` | `~+4` | `MemoryNotFoundError`. |

## Steps

- [ ] **1. Extend the contracts.** `MemoryKind = preference | fact | feedback`. `MemorySource = run | approval | rejection | manual`. `text` is 3 to 280 characters, and `counterparty` is up to 200.
- [ ] **2. Write `MemoryRow`.** Index `(owner_id, active)`. `server_default=func.now()` for both timestamps.
- [ ] **3. Generate the migration.** `uv run alembic -n agent revision --autogenerate -m "add memories"`.
    - *Done when* `uv run alembic -n agent upgrade head` creates the table, and `downgrade -1` drops it.
- [ ] **4. Write `MemoryRepository` and the ranking.** Every query filters by `owner_id`. Updating or deleting another owner's memory raises `MemoryNotFoundError`.
    - *Done when* the repository tests pass against the compose DB.

## Changes

> [!NOTE]
> Snippets are orientative.

```python
def rank_for_instruction(memories, instruction, limit):
    lowered = instruction.casefold()
    def group(memory):
        if memory.counterparty and memory.counterparty.casefold() in lowered:
            return 0
        return 1 if memory.counterparty is None else 2
    newest_first = sorted(memories, key=lambda memory: memory.updated_at, reverse=True)
    return sorted(newest_first, key=group)[:limit]
```
