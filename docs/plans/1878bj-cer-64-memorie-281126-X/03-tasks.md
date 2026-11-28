# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI for every dependency and migration: `uv run alembic -n agent revision --autogenerate`. See [the rule](../1878bj-cer-60-basic-monorepo-base-271126-X/01-proposal.md#rule-native-cli-first-mandatory).

### [Memory store](04-implementation/01-memory-store/spec.md)
- [x] Extend `contracts/memory.py`
- [x] Write `MemoryRow` and register the agent model modules in `alembic/env.py`
- [x] Generate the agent migration with the Alembic CLI
- [x] Write `MemoryRepository` and the recall ranking
- [x] **Commit.** `feat(memory): add memories table in the agent db` ← after steps 1-4

### [Memory pipeline](04-implementation/02-memory-pipeline/spec.md)
- [x] Add `MemorySettings`
- [x] Write the `MemoryJudge` Protocol, `OpenAIDecisionsJudge` and `OffJudge`
- [x] Register the `MEMORY_EXTRACTOR` prompt and write the extraction call
- [x] Write `MemoryService` (pipeline, recall, CRUD) and wire it in `container.py`
- [x] **Commit.** `feat(memory): gate with luna, write with claude, verify with luna` ← after steps 5-8

### [Agent and approvals](04-implementation/03-agent-and-approvals/spec.md)
- [x] Inject recalled memories into the agent prompt and log `memories_recalled`
- [x] Call `remember_run_later` when a run finishes
- [x] Call `remember_decision_later` after approve and reject
- [x] Add the `/memories` router
- [x] **Commit.** `feat(agent): recall memories in runs and learn from feedback` ← after steps 9-12

### [Memories page](04-implementation/04-memories-page/spec.md)
- [x] Add the API calls and types
- [x] Write the `/memories` page and the nav link
- [x] Show `memories_recalled` in the run timeline
- [x] **Commit.** `feat(console): add memories page` ← after steps 13-15

### Post-Implementation Quality Gate
- [x] Run a quality pass (done as one self-review, see notes) over the change: a **bug sweep** (concrete `file:line` findings) and a **polish** pass applied directly to the changed files.
- [x] **Commit the gate's changes.** `fix: {subject}` for bug fixes, `refactor: {subject}` for polish.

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

## Implementation notes (2026-11-28)

Built on branch `claude/project-thread-a4mia7` (off `main` after CER-60). The us-implementation skill was not available in the cloud session, so the task list above was followed by hand, one commit per unit.

Deviations from the plan, and why:
- **No `extraction.py`.** The Claude call is four lines, so it lives in `MemoryService._extract`. `MemoryDraft` and `MemoryDrafts` sit in `contracts/memory.py` so the prompt registry can declare the response schema without importing the memory module.
- **`recall` returns `MemoryRecord`.** The CER-60 `MemoryPrecedent` stub was never used, so it was replaced instead of kept next to the new type.
- **No `m1…m8` ids in the prompt.** The agent cites memories in plain words, and the run log stores the real memory ids in `memories_recalled`.
- **Empty OpenAI key = judge off.** `.env.example` ships empty keys, which pydantic reads as `""`, not `None`. The container treats a blank key like a missing one and logs `memory_judge_off`.
- **Memory tasks are not tied to an owner in `ExecutionRegistry`.** Stopping a user's run (CER-65) must not cancel a memory extraction in flight.
- **Quality gate** was a single self-review pass, not two subagents.

Verified: 49 backend tests against the compose Postgres (Luna mocked with `httpx.MockTransport`, Claude with a fake gateway), `ruff`, `lint-imports`, `next build`, and the page driven in Chromium (add, edit, turn off, phone width), and memory CRUD with curl against the running API (delete, 404 on a second delete). Not verified live: no Anthropic or OpenAI key in the session, so the thresholds (0.6 / 0.3 / 0.7) are starting points to tune with real examples.
