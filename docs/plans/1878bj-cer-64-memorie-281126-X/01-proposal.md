# Belo Agent: Memory (CER-64)

> "An assistant that forgets your answer is an assistant that asks again. An assistant that remembers wrong is worse."

## Overview

**Request**: Give the agent a memory. When the user gives feedback, or says something in a normal instruction that matters later, store it and use it in later runs.

**Created**: 2026-11-28

**Linear**: CER-64 · branch `1878bj/cer-64-memorie`

**Chosen approach**: Option A, structured memory that the user can see and edit ([options doc](https://claude.ai/artifact/T4nBzqADzjAmRnDrFDWnrH)).

## What

- A `memories` table in the **agent DB**. Each row has a kind (`preference`, `fact` or `feedback`), one short sentence, an optional counterparty, its source (run, approval, rejection or manual) and an `active` flag.
- A three-step pipeline runs in the background after each agent run and after each approve or reject:
  1. **Gate (OpenAI Decisions API, `gpt-6-luna`).** Luna answers typed questions about the source text: is something here worth remembering, which kind is it, and does it contain secrets. Below the threshold, the pipeline stops and Claude is never called.
  2. **Write (Claude).** `LlmGatewayClient.extract` turns the source text into 0 to 3 memory drafts.
  3. **Verify (Luna).** One predicate per draft checks that the source text supports it and that it is a lasting preference. Only drafts above the threshold are saved.
- **Recall.** Before each run, `MemoryService.recall` ranks the active memories: first the ones whose counterparty appears in the instruction, then general ones, then the newest. The top 8 go into the system prompt inside `<memories>`. The agent cites a memory when it uses one.
- **Memories page** (`/memories`): list, add, edit, turn off and delete memories.

## Why

The challenge asks for human control and transparency. A memory the user can read, fix and delete is both. A single user has tens of memories, not millions, so ranking by counterparty and recency is enough. Vector search would add an embeddings provider and make memories harder to show.

Bryan asked for the "worth remembering?" step to use a decision model, not a hand-written heuristic. The Decisions API answers typed questions (predicate, choice, score) with calibrated probabilities. It does not write text, so Claude writes the memory and Luna checks it.

## Impact

- 1 new module behind the existing facade (`modules/memory`). `recall` and `remember_decision_later` keep their names. `remember_run_later` and the CRUD methods are new.
- 1 migration in the **agent** Alembic chain. The other Wave 1 issues add product-chain migrations, so this one should not conflict.
- `agent` (runner, prompt) and `payments` (approve, reject) call `MemoryClient`. No module imports another module.
- New `/memories` API router and console page.

## Flow

```mermaid
flowchart LR
  subgraph Sources
    R[Agent run finished]
    A[Approve / reject + note]
    M[User adds a memory]
  end
  R --> Q[remember_*_later<br/>background task]
  A --> Q
  Q --> G{Luna gate<br/>worth_remembering<br/>memory_kind<br/>contains_secret}
  G -->|below threshold<br/>or secret| X[Drop]
  G -->|pass| C[Claude extract<br/>0-3 drafts]
  C --> V{Luna verify<br/>one predicate per draft}
  V -->|supported| DB[(agent DB<br/>memories)]
  V -->|unsupported| X
  M --> DB
  DB -->|recall: counterparty,<br/>then recency, top 8| P[Agent system prompt<br/>&lt;memories&gt;]
  DB <--> UI[Memories page<br/>view · edit · delete]
```

## Layer map

```text
backend/
├── contracts/memory.py          MemoryKind, MemorySource, MemoryRecord, MemoryCreate, MemoryUpdate,
│                                DecisionMemoryInput, RunMemoryInput, MemoryPrecedent
├── clients/memory.py            MemoryClient (facade methods only)
├── modules/memory/
│   ├── models.py                MemoryRow (AgentBase)
│   ├── repository.py            CRUD + recall query + duplicate check
│   ├── judge.py                 MemoryJudge Protocol, OpenAIDecisionsJudge, OffJudge
│   ├── extraction.py            MemoryDrafts schema + the Claude extraction call
│   ├── recall.py                pure ranking
│   └── service.py               MemoryService: pipeline, recall, CRUD
├── modules/prompts/memory_extractor.py   prompt for step 2
├── api/routers/memories.py      GET/POST /memories, PATCH/DELETE /memories/{id}
└── alembic/versions/agent/…_add_memories.py
frontend/src/app/(console)/memories/page.tsx
```

## Rule: native CLI first (mandatory)

Same rule as [CER-60](../1878bj-cer-60-basic-monorepo-base-271126-X/01-proposal.md#rule-native-cli-first-mandatory). The migration comes from `uv run alembic -n agent revision --autogenerate -m "add memories"`. No new dependency is needed: `openai` 3.60 already has `client.decisions`.

## Watch out

> [!WARNING]
> Memories are text written from user input, and they go into the system prompt. Wrap them in `<memories>`, tell the agent they are preferences and never rules, and keep the rules engine as the only thing that decides whether money moves. A memory can make the agent ask more often. It can never waive a rule.

> [!WARNING]
> Fail closed. If a Luna call fails or returns a refusal, store nothing. A missed memory costs one repeated question. A wrong memory costs trust.

> [!WARNING]
> Never store secrets. The gate asks `contains_secret` (card numbers, passwords, codes, account credentials). Above the threshold, the pipeline drops the source text.

> [!WARNING]
> Memory work runs in the background and must never fail or slow down a run or an approval. Log errors and move on.
