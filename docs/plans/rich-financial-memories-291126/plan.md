# Rich financial memories in the Memory section

Source: Bryan, 2026-11-29, after the E2E test with his 12 BCI statements. The Memory section
showed 1 memory ("compras en línea"). He wants a memory for each service he uses (Uber,
Rappi, Sparta, with how often and how much), his card behaviors and the notable things the
statements show, all in the Memory section. Reference design: `vera_work/subsystem-memory-gen-ai`
(signals → reconcile → facts; episodic events + semantic facts).

## Why there was only 1 memory

- The module already follows the reference design (signals, reconcile, two layers). Only facts
  reach the Memory section, and a trait fact needs 3+ observations and confidence ≥ 0.55.
- The window was 183 days, and the extraction dropped the USD section of the BCI statements
  (13 of 41 USD rows), so Uber had 1 row instead of 18.
- 11 signals came out; 1 passed the promotion rule. Events were stored but never shown.

## Choices (recommended options; Bryan was asked to confirm)

1. Service usage: one memory per merchant with real spend in the window, with count, total,
   average per purchase, months active and the last date. No minimum count.
2. Window: 365 days (the 12 months that a user uploads).
3. Notable events go to the Memory section as a new kind `event` ("Evento"), with a filter.
4. Card behavior memories: interest, late interest, fees and taxes that the card charged.

## Changes

| # | Area | Change |
|---|---|---|
| 1 | `prompts/statement_extraction.py` | Extract rows from every section (national CLP and international USD); in the USD section use the US$ column; keep each amount with the description on its own line. |
| 2 | `financial_memory/service.py` | `WINDOW_DAYS = 365`. Bridge events to memories (`MemoryKind.EVENT`, text "mes año · título: narrativa"). |
| 3 | `financial_memory/normalize.py` | Cleaner `display_name` ("UBER *TRIP HELP.UBER.COM" → "Uber"): brand before `*`, drop domains, country codes, corporate suffixes and repeated tokens. Merchant keys do not change, so fact ids stay stable. |
| 4 | `signals/traits.py` | New `trait_service_usage` (dimension `service_usage`) for merchants with fewer than 3 purchases; `trait_merchant_affinity` (3+) keeps its predicate and gets the same numbers. New `trait_card_charge` (dimension `card_behavior`) per charge family from non-merchant debits. |
| 5 | `reconcile.py` | Service usage and card charge traits promote with 1 observation. |
| 6 | `service.py` `default_statement` | Fixed, numeric templates for affinity, service usage and card charges; the model does not rewrite them (exact numbers, no cost). |
| 7 | `salience.py` | 10 score levels (1–10) instead of 11, so the Decisions API accepts the question. |
| 8 | `contracts/memory.py` + frontend Memory page | New kind `event` ("Evento") with a filter; the `statement` source shows "Estado de cuenta". |

## Not in scope

- Installment fingerprint (bug 4 of the E2E report), category share currency (bug 7), advisor
  on statements (bug 8). They stay in the E2E report.

## Verification

- Unit tests for the new traits, display names, reconcile promotion and the event bridge.
- `uv run pytest` and the frontend build.
- Re-ingest the 12 BCI statements for a new user, check the USD rows against the PDFs, and
  take screenshots of the Memory section (evidence in `docs/evidence/rich-financial-memories/`,
  with merchant names only; no PDFs, passwords or statement files in git).
