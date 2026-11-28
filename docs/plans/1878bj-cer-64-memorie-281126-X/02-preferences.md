# User Preferences & Decisions

## 👤 Configuration Preferences

- **Context Level**: Superficial
- **Participation Level**: Equilibrado
- **Detail Level**: Neutral

## 💬 Q&A and Rationale

### 🏷️ Approach

**Q:** Which memory design?
**A:** Option A, structured memory (chosen by Bryan on 2026-11-28).
**Decision:** A `memories` table in the agent DB with kind, text, counterparty, source and an active flag. Recall ranks by counterparty and then recency, and the user can view, edit and delete every memory.
**Rejected:** B, a langmem port on pgvector, needs an embeddings provider, and its memories are harder to show and edit. C, Claude's native memory tool, gives less control over what is stored.

**Q:** What decides whether something is worth remembering?
**A:** A decision model: OpenAI's Decisions API with `gpt-6-luna` (Bryan, 2026-11-28).
**Decision:** Luna gates every source text with typed questions before Claude is called, and checks every draft before it is saved. Thresholds are settings.
**Rejected:** A hand-written heuristic, or Claude deciding by itself. Bryan wants a calibrated, cheap classifier that is separate from the writer.

**Docs checked (2026-11-28):** [Decisions guide](https://developers.openai.com/api/docs/guides/decisions), [launch post](https://openai.com/index/decisions-api/) and the `openai` 3.60 SDK types:
- The API is generally available. `POST /v1/decisions`. `gpt-6-luna` is the only model.
- 1 to 400 questions per request. Types: `predicate` (returns `probability`), `choice` (returns `choice`, `probabilities`, `confidence`) and `score` (2 to 10 levels). Any answer can be a `refusal`.
- It is for classification and routing. It does not generate text or extract objects; OpenAI points to Structured Outputs for that. So Claude writes, and Luna judges.
- Pricing: $0.10 per 1M input tokens and no charge for output. The guide says to "use labeled examples from your application to set thresholds", so the defaults below are starting points.

### 🏷️ Pipeline

**Q:** Which questions does the gate ask?
**A:** Three questions in one request:
- `worth_remembering` (predicate): does the text show a lasting preference, fact or correction that would change how the agent handles future requests?
- `memory_kind` (choice): `preference`, `fact`, `feedback` or `none`.
- `contains_secret` (predicate): does it contain a card number, password, PIN, code or credential?

**Decision:** Remember when `worth_remembering ≥ 0.6`, `contains_secret < 0.3` and `memory_kind ≠ none`. The kind goes to Claude as a hint.

**Q:** How does verification work?
**A:** One request with one predicate per draft: "The user said or showed this lasting preference: «draft»". The input is the same source text. A draft is kept when its probability is at least 0.7.

**Q:** Which sources feed the pipeline?
**A:** (1) A finished agent run: the instruction, the verdict and the agent summary. (2) An approve or a reject, with the human note when there is one. (3) Manual memories from the page, which skip the pipeline.

**Q:** What happens without an OpenAI key?
**A:** `BELO_MEMORY__BACKEND=off` (or no key) uses `OffJudge`, which never remembers. Recall and manual memories still work. The container uses `BELO_MEMORY__OPENAI_API_KEY`, and falls back to the guardrails key.

### 🏷️ Recall and prompt

**Q:** How are memories chosen for a run?
**A:** Active memories only. First the memories whose counterparty appears in the instruction (case-insensitive), then the ones with no counterparty, then the rest, newest first inside each group. The limit is 8.

**Q:** How does the agent use them?
**A:** They go into the system prompt inside `<memories>`, each with a short id (`m1`…`m8`). The agent follows them as preferences, never as rules. When one changed what it did, it says so in its summary ("You told me Netflix is fine up to 20 USD."). The run log gets a `memories_recalled` event with the ids and texts.

### 🏷️ Decisions taken by the agent (not asked)

- **Agent DB, not product DB.** CER-60 reserved the agent DB for memory, and it keeps this migration off the product chain that four other threads change.
- **Duplicates:** skip a draft whose normalized text (lowercase, collapsed spaces) matches an active memory of the same owner.
- **Length:** at most 280 characters per memory, the same as other short-note limits.
- **Delete is a hard delete.** "Turn off" (`active=false`) is the soft option on the page. CER-63 will audit memory changes later.
- **Approvals with no note** still go through the gate, since approving an over-limit payment says something about the user. Luna decides if it is worth keeping.
- **Background tasks** use the existing `ExecutionRegistry`, so shutdown cancels them cleanly.
