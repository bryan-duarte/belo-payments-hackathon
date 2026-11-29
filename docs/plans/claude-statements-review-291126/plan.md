# Statements as reviewable, queryable user data

## Problem

Bryan asked (2026-11-29): after onboarding, every bank statement the agent read must
become information tied to the user. Agents must be able to analyze the user's past
transactions, and the user must be able to open, from the console, the statements that
their memories were built from. It must work for every intake path (Gmail search,
manual upload during onboarding, WhatsApp/bill intake).

## What already exists (checked 2026-11-29)

- All three intake paths end in `StatementsService` (`discover`/`register`/`ingest` for
  Gmail, `ingest_bytes` for upload and WhatsApp, `upload` for the API).
- Each statement is a `statements` row per owner with the encrypted original PDF
  (`pdf_enc`) and the header (period, due date, totals, card).
- Every extracted row is a `statement_transactions` row per owner, deduplicated by
  fingerprint. Financial memory facts keep `support.transaction_ids` pointing at them.

## Gaps

1. No agent tool reads statement history. The chat agent's `list_transactions` covers
   only 90 days and raw rows; research and bill-order runs have no transaction tool.
2. No API returns one statement with its transactions, nor its PDF.
3. The console has no page for statements.

## Decisions (Bryan, 2026-11-29)

- Console: **only a Cartolas page** (list of statements, PDF and transactions per
  statement). Memory rows do not link to their sources.
- Agent tool: **all agents** (chat, research, bill order) get it.

## Changes

### Backend (product DB, no migration)

1. `contracts/statements.py`: `StatementDetail` (view + period start, received at,
   bank name, transactions), `TransactionQuery` (dates, text, direction, bank,
   currency, amount range, statement, limit) and `TransactionSearch` (rows, matched
   count, totals per currency and direction, top descriptions by spend).
2. `StatementsRepository`: `detail_row`, `statement_transactions`, `search_transactions`
   (SQL filters + aggregates, owner-scoped).
3. `StatementsService`: `statement_detail`, `statement_pdf` (returns the PDF decrypted
   with the user's stored bank password; the original if it is not encrypted or the
   password is missing), `search_transactions`.
4. API: `GET /statements/transactions`, `GET /statements/{id}`,
   `GET /statements/{id}/pdf` (inline `application/pdf`, owner-scoped, 404 otherwise).

### Agent

5. `modules/agent/history_tools.py`: `list_statements` and `search_statement_transactions`
   (read-only, owner-scoped, capped rows, aggregates so the model does not sum by hand).
   Added to every run purpose in `toolsets.py`.

### Frontend (Spanish, Chile; DESIGN.md)

6. New console section **Cartolas** (`/statements`): statements grouped by bank with
   period, card, source (Gmail, subida, WhatsApp), status, total and row count.
7. Detail (`/statements/[id]`): header summary, "Abrir PDF" (fetched with the session
   token, opened as a blob), transaction table with search and cargo/abono filter and
   totals.

### Not changed

`modules/financial_memory`, statement extraction and the Memory page belong to the
"real bank statements" thread (its PR merges first).

## Done when

- Backend tests cover the new repository/service/API/tool paths and the full suite passes.
- One Alembic head per DB (no new migration).
- End to end in the UI with Bryan's 12 BCI statements: upload in onboarding, open the
  Cartolas page, open a statement's PDF and transactions, ask the agent about past
  spending and see it call the tool. Screenshots in `EVIDENCE.md`.
