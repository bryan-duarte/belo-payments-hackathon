# Memory pipeline

| | |
|---|---|
| **What changes** | After a run or a human decision, Luna decides whether there is something worth remembering, Claude writes it, and Luna checks it before it is saved. |
| **Who notices** | The user, through memories that show up on the page and in later runs. |
| **Files** | ~3 new · 4 edited · 0 deleted |
| **Depends on** | [Memory store](../01-memory-store/spec.md) |

## Today → Proposed

**Today.** Nothing is learned from runs or approvals.

**Proposed.** `MemoryService.remember_run_later` and `remember_decision_later` spawn a background task: gate → extract → verify → save.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/core/config.py` | `EDIT` | `~+15` | `MemorySettings` (`BELO_MEMORY__`): `backend`, `openai_api_key`, `model`, `remember_threshold=0.6`, `secret_threshold=0.3`, `verify_threshold=0.7`, `recall_limit=8`. |
| `backend/modules/memory/judge.py` | `NEW` | `~+120` | `MemoryJudge` Protocol, `OpenAIDecisionsJudge`, `OffJudge`. |
| `backend/modules/memory/extraction.py` | `NEW` | `~+40` | `MemoryDrafts` schema (max 3) and `extract_drafts`. |
| `backend/modules/prompts/memory_extractor.py` | `NEW` | `~+30` | `MemoryExtractorPrompt`. |
| `backend/contracts/prompts.py` · `backend/modules/prompts/registry.py` | `EDIT` | `~+3` | `PromptId.MEMORY_EXTRACTOR`. |
| `backend/modules/memory/service.py` | `EDIT` | `~+130` | Pipeline, recall and CRUD. |
| `backend/clients/memory.py` | `EDIT` | `~+30` | Facade methods. |
| `backend/container.py` | `EDIT` | `~+15` | Builds the judge and `MemoryService`. |

## Steps

- [ ] **5. Add `MemorySettings`.** `backend: Literal["openai_decisions", "off"]`.
- [ ] **6. Write the judge.** `gate(source_text) -> GateResult(remember, kind, probabilities)` and `verify(source_text, drafts) -> list[bool]`. Any `OpenAIError` or `refusal` means "do not remember".
    - *Done when* tests with `httpx.MockTransport` cover: pass, below threshold, secret, `none` kind, refusal, outage, and verify keeping only supported drafts.
- [ ] **7. Write the extraction.** System prompt: write short, third-person sentences about the user ("Prefers to be asked before any payment to new merchants."). Never copy secrets. Return `[]` when nothing lasting is there.
- [ ] **8. Write `MemoryService`.** Owns the judge, `LlmGatewayClient`, `PromptsClient`, the repository and the `ExecutionRegistry`. The `*_later` methods never raise.
    - *Done when* a pipeline test with a fake judge and a fake LLM stores exactly the verified, non-duplicate drafts.

## Changes

```python
GATE_QUESTIONS = [
    {"type": "predicate", "name": "worth_remembering", "instructions": "The input shows a lasting preference, fact about the user, or correction of the assistant that should change how future money requests are handled. One-off requests with no lasting signal are false."},
    {"type": "choice", "name": "memory_kind", "instructions": "What kind of lasting information does the input contain?", "choices": [
        {"value": "preference", "description": "How the user wants things done"},
        {"value": "fact", "description": "A stable fact about the user or a counterparty"},
        {"value": "feedback", "description": "A correction of the assistant's behaviour"},
        {"value": "none", "description": "Nothing lasting"}]},
    {"type": "predicate", "name": "contains_secret", "instructions": "The input contains a card number, password, PIN, one-time code or other credential."},
]
```

> [!DECISION]
> Luna never writes text, and Claude never decides alone. Two cheap Luna calls bracket one Claude call, and Claude is skipped entirely when the gate says no.
