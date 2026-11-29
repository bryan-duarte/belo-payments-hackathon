# Show research outcomes in the Inbox

**Created**: 2026-11-29
**Decision**: Bryan picked "Derive from run events" for the offer count on 2026-11-29. The look (badge, muted row, "Con ofertas" filter) follows the recommended option of the design card.

## Why

Finished "Promos para X" research runs all looked the same in the Inbox ("Terminada" plus the summary), so Bryan had to open every thread to learn whether the agent found anything. A run that found offers must stand out from one that came back empty.

## What

1. **Structured outcome, no migration.** `RunView.offers_found` is the total number of offers in the run's `findings_recorded` events, computed by a correlated subquery in `AgentRepository.get_run` and `list_runs`. NULL when the run recorded no findings.
2. **Inbox item.** `InboxItem.offers_found` is set only for a completed research run (`purpose = research`). A completed research run that never recorded findings counts as 0. Every other item stays `null`, so nothing else changes.
3. **List row.**
   - Found: violet-soft mark with a tag icon, semibold title and a violet "2 ofertas" pill.
   - Empty: gray mark, regular slate title, a gray "Sin ofertas" pill and the summary in smoke.
   - The "Terminada ·" prefix is dropped for these rows, since the pill carries the outcome.
4. **Filter.** A new "Con ofertas" label under "Agente" lists only the runs that found something, with its count.
5. **Thread header.** A research run shows the same pill beside its status tag.

## Files

- `backend/contracts/agent.py`, `backend/contracts/inbox.py`: the `offers_found` field.
- `backend/modules/agent/repository.py`: `OFFERS_FOUND` subquery.
- `backend/modules/inbox/service.py`: `_offers_found`.
- `frontend/src/lib/types.ts`, `frontend/src/components/inbox/InboxList.tsx`, `InboxScreen.tsx`, `RunThread.tsx`.
- Tests: `backend/tests/test_inbox_research_outcome.py`, plus an `offers_found` assertion in `test_scheduled_agents.py`.

## Evidence

See `evidence/EVIDENCE.md`.
