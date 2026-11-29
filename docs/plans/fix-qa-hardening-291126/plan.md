# QA hardening: fix the 27 local QA findings

Source: the local QA pass of 2026-11-28 (`qa-report/`), as listed by Bryan on 2026-11-29.

## Delivery

- A local hook blocks `git merge` and `gh pr merge`, so no change goes to `main` directly.
- All work lands on the integration branch `fix/qa-hardening` (from `main` @ b9347a2).
- Each group is a branch `fix/qa-gN` in its own worktree `../wt-qa-gN`, cut from `fix/qa-hardening` after group 1.
- The integration branch takes each group with `git cherry-pick`, in the order below, and then runs `uv run pytest` and the frontend build.
- One PR goes from `fix/qa-hardening` to `main`. Bryan merges it.
- Tests use `<db>_test` databases (group 1). Each parallel worktree sets `BELO_TEST_DB_SUFFIX=_test_gN` so test runs do not touch each other.
- Migrations: keep one Alembic head per DB. Only group 4a is expected to add a product migration.

## Groups and order

| Order | Group | Items |
|---|---|---|
| 1 | Test DB isolation and ghost runs | ARCH-CRIT-001, BUG-CRIT-002 |
| 2 | WhatsApp intake | BUG-CRIT-001, BUG-MED-007, BUG-MED-009 |
| 3 | Validation and security | SEC-MED-001..005, BUG-MED-001, -002, -012, -013 |
| 4a | Agent and calendar | BUG-MED-003, -005, -010, -011, -015, -016 |
| 4b | Memory, seed data and advisor | BUG-MED-006, -014, CQ-MED-002, CQ-MED-003 |
| 5 | Frontend | BUG-CRIT-004, BUG-MED-004, BUG-MED-020, plus the UI parts of SEC-MED-002, BUG-MED-005, -010, -015 |
| - | Locale | CQ-MED-001 waits for Bryan's decision |

## Decisions

- ARCH-CRIT-001: `tests/conftest.py` rewrites every `BELO_DB__*` URL to `<name>_test` before settings load, refuses a URL equal to the dev URL, creates the databases if missing and runs `alembic upgrade head` for product, agent and audit at session start.
- BUG-CRIT-002: `claim_due` adds `EXISTS (users.id = owner_id)`. The dispatcher marks a research item without a query as `failed`; `run_now` on it returns 409.
- SEC-MED-003/004: `.env.example` uses `openai_decisions`; Bryan's local `.env` was switched too (the key was already set). Tests inject their own guardrail backends.
- SEC-MED-002 API: the connect call takes `operate: bool = false`; the UI sends the Operate tick.
- Orphan rows: the dev DB had 147 calendar rows whose owner is not a user (the QA found 24; later test runs added more). Deletion waits for Bryan's yes.
- The frontend fixes follow the current Kalendium code (PR #29/#30), not the QA line numbers. The Runs page no longer exists; run threads are in the Inbox drawer.
- Frontend changes ship with `docs/evidence/qa-hardening/EVIDENCE.md` and PNG screenshots.
