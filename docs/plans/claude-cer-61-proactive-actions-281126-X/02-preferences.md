# User Preferences & Decisions

## 💬 Q&A and Rationale

### 🏷️ Scheduling

**Q:** How does the advisor run on a schedule?
**A:** A. In-process scheduler plus "Scan now" (Bryan, 2026-11-28).
**Decision:** APScheduler `AsyncIOScheduler` started in the FastAPI lifespan, one daily cron job, guarded by `pg_try_advisory_lock`. `POST /advisor/scan` runs the same scan on demand.
**Rejected:** B, a durable Postgres job queue, adds a worker for a demo. C, external cron, depends on the undecided deploy stack.

### 🏷️ Autonomy

**Q:** Can the advisor act without asking?
**A:** No. Suggestions only.
**Decision:** Accepting a suggestion is the only way an action runs. Payments start an agent run, so the rules engine decides `EXECUTE`, `REVIEW` or `BLOCK` as usual.
**Rejected:** Auto-freezing a card on an unknown charge is tempting, but it breaks the human-control must-have.

### 🏷️ Detection

**Q:** LLM or rules for finding things?
**A:** Deterministic detectors.
**Decision:** Pure functions over history, with fingerprints for idempotency. The scan window is 60 days, not 30, because a monthly pattern needs two occurrences.
**Rejected:** An LLM scan per user per day costs tokens and can change its findings between runs.
