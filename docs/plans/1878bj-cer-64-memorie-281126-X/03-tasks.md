# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI for every dependency and migration: `uv run alembic -n agent revision --autogenerate`. See [the rule](../1878bj-cer-60-basic-monorepo-base-271126-X/01-proposal.md#rule-native-cli-first-mandatory).

### [Memory store](04-implementation/01-memory-store/spec.md)
- [ ] Extend `contracts/memory.py`
- [ ] Write `MemoryRow` and register the agent model modules in `alembic/env.py`
- [ ] Generate the agent migration with the Alembic CLI
- [ ] Write `MemoryRepository` and the recall ranking
- [ ] **Commit.** `feat(memory): add memories table in the agent db` ← after steps 1-4

### [Memory pipeline](04-implementation/02-memory-pipeline/spec.md)
- [ ] Add `MemorySettings`
- [ ] Write the `MemoryJudge` Protocol, `OpenAIDecisionsJudge` and `OffJudge`
- [ ] Register the `MEMORY_EXTRACTOR` prompt and write the extraction call
- [ ] Write `MemoryService` (pipeline, recall, CRUD) and wire it in `container.py`
- [ ] **Commit.** `feat(memory): gate with luna, write with claude, verify with luna` ← after steps 5-8

### [Agent and approvals](04-implementation/03-agent-and-approvals/spec.md)
- [ ] Inject recalled memories into the agent prompt and log `memories_recalled`
- [ ] Call `remember_run_later` when a run finishes
- [ ] Call `remember_decision_later` after approve and reject
- [ ] Add the `/memories` router
- [ ] **Commit.** `feat(agent): recall memories in runs and learn from feedback` ← after steps 9-12

### [Memories page](04-implementation/04-memories-page/spec.md)
- [ ] Add the API calls and types
- [ ] Write the `/memories` page and the nav link
- [ ] Show `memories_recalled` in the run timeline
- [ ] **Commit.** `feat(console): add memories page` ← after steps 13-15

### Post-Implementation Quality Gate
- [ ] Run a two-subagent quality pass over the change: a **bug sweep** (concrete `file:line` findings) and a **polish** pass applied directly to the changed files.
- [ ] **Commit the gate's changes.** `fix: {subject}` for bug fixes, `refactor: {subject}` for polish.

## Task Order

```mermaid
flowchart LR
  M1[01 Memory store] --> M2[02 Memory pipeline]
  M2 --> M3[03 Agent and approvals]
  M3 --> M4[04 Memories page]
  M4 --> QG[Quality gate]
```

## Merge notes

- Suggested merge order across Wave 1: **64**, 62, 66, 63, 61, 65. This issue merges first.
- The migration is in the **agent** chain (`down_revision = 685b221dd0c5`). If another issue adds an agent migration first, rebase `down_revision` onto it before merge.
- Shared files: `container.py`, `api/routers/__init__.py`, `core/config.py`, `contracts/agent.py` (one new event type), `ConsoleShell.tsx` (one nav item).
