# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI: `uv add "apscheduler>=3.11,<4"`, `uv run alembic -n product revision --autogenerate -m "add advisor suggestions"`.

### [Proactive advisor](04-implementation/01-proactive-advisor/spec.md)
- [x] Add `contracts/advisor.py`
- [x] Write the four detectors
- [x] Add the `suggestions` table and repository with the advisory lock
- [x] **Commit.** `feat(advisor): add detectors and suggestions storage` ← after steps 1-3
- [x] Write `AdvisorService` (scan, scan everyone, accept, dismiss) and `AdvisorScheduler`
- [x] Add `AdvisorClient`, the router, the error mapping and the lifespan hook
- [x] Add `AuthClient.list_user_ids`
- [x] **Commit.** `feat(advisor): schedule daily scans and expose scan now` ← after steps 4-6
- [x] Tests for detectors, idempotency, accept, dismiss, lock and scheduler
- [x] Write this plan
- [x] **Commit.** `docs(plans): add cer-61 proactive advisor plan` ← after steps 7-8
- [x] Merge main (CER-65 inbox), repoint the migration onto `d34836ed0166`
- [x] Feed open suggestions into the inbox (`AdvisorClient.list_open` as the `SuggestionSource`)
- [x] Console: "Scan now" button, suggestion thread with Accept and Dismiss, `GET /advisor/suggestions/{id}`
- [x] Screenshot evidence in [EVIDENCE.md](EVIDENCE.md)
- [ ] Before merge: repoint the migration again if another product migration lands first
