# Multi-bank statement uploads

## Problem

A user can upload PDFs for one bank at a time, at most 12 files, only from onboarding.
People with cards in several banks (often in several countries) must repeat the form,
and the Cartolas page has no way to add statements later. Financial memories look back
only 365 days.

## Proposal

1. One uploader with one row per bank. Each row has its own file picker and file count.
   A running total shows "N de 24 PDF". One submit sends every file.
2. Limits: up to 24 PDFs per upload, up to 5 banks per upload, and at most 5 distinct
   banks with uploaded statements per user (checked on the server, Spanish error).
   The onboarding bank selector keeps its limit of 10.
3. `POST /onboarding/uploads` takes a repeated `banks` field, one per file, in file order.
   The onboarding step ingests per bank. Locked banks get the existing password form,
   one bank after the other.
4. The Cartolas page gets a "Subir cartolas" panel with the same uploader, backed by
   `POST /statements/uploads`. Locked banks show an inline password field
   (`POST /banks/{slug}/password`). After the ingest, a backfill refreshes financial memories.
5. Financial memory window: 365 -> 730 days. The Gmail discovery window stays as is.
6. A bank keeps every PDF password that worked (Banco Falabella account cartolas and CMR card
   statements use different RUT forms) and tries each before asking.

## Out of scope

- Calendar and inbox pages (other threads own them).
- New migrations: the 5-bank cap reads the existing `statements` table.
