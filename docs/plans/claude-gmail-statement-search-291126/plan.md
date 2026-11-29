# Find bank statements in Gmail for any bank

## Problem

Bryan asked (2026-11-29): when a user connects Gmail in onboarding, the search must find
their bank statements whatever banks they picked. His two real examples:

| Bank | Sender | Subject | PDF | Password |
|---|---|---|---|---|
| BCI credit card | `bci@eeccvirtual.cl` | Estado de Cuenta Tarjeta de Credito Bci | `EECCvirtual.pdf` (`application/octet-stream`) | RUT without check digit |
| Banco Falabella account | `cartoladigital@bancofalabella.cl` | Bryan Javier, adjuntamos tus Cartolas Banco Falabella | `ECBF_CC_202609_….pdf` | RUT with check digit |
| CMR Falabella credit card (found during the audit) | `estadodecuenta@cmr.cl` | Información CMR Mastercard Elite Vencimiento 30 Noviembre 2026 | `Estado de Cuenta CMR_112026_….pdf` | RUT without check digit |

## Audit of the old search (checked on Bryan's Gmail, read-only, 2026-11-29)

Discovery is code, not a free agent: `discovery.gmail_query` builds one Gmail query per bank,
`GmailService.search` runs it through Composio, and an LLM decision keeps statement emails.

1. **BCI: 0 found.** The query was `from:(bci.cl OR mail.bci.cl)`. BCI mails from
   `eeccvirtual.cl`, a third-party mailer. Many banks do this (Falabella uses Xerox's mailer).
2. **CMR Falabella: 0 found.** `cmr.cl` was not a Falabella sender.
3. **Falabella cartolas: found by Gmail, but at risk.** The search calls `GMAIL_FETCH_EMAILS`
   with `include_payload=false`. Composio's docs say light modes "may omit attachmentList
   entirely", and an email with no attachment list is dropped as "no PDF". The fallback
   check (used when the classifier fails) looked for "estado de cuenta" or "cmr" only, never
   "cartola".
4. **Banks outside the two-bank catalog** were searched with the full name as an exact
   phrase AND a statement word in the subject, so "Santander México" needed that exact
   phrase in the email.

## How banks email statements (research summary)

- **Chile and LatAm:** a PDF attachment, usually locked with the RUT/DNI/CPF, sent from the
  bank's domain or a mailer's (eeccvirtual.cl, web2print.cl). Words: estado de cuenta, EECC,
  cartola (CL), resumen de cuenta/tarjeta (AR, UY), extracto (CO, ES), fatura (BR).
- **Mexico:** PDF (often with a CFDI XML) for many banks; others only notify.
- **USA and Canada:** mostly a "your statement is ready" notice with a link behind login;
  few attach the PDF. Words: statement, e-statement; relevé in Quebec.

## Decisions (Bryan, 2026-11-29)

- Emails that only link to the statement: **ignore them** (only emails with an attached PDF
  count).

## Changes

1. `statements/banks.py`
   - `KnownBank.sender_domains` are now hints: BCI adds `eeccvirtual.cl`, Falabella adds
     `cmr.cl`. The `subject_words` field is gone (one shared list now).
   - `search_names(bank)`: the name, the name without a catalog country suffix
     ("Santander México" → santander), and a one-word brand ("Banco Falabella" → falabella).
     Names containing a shorter name are dropped: Gmail matches them anyway, and a query
     with too many terms makes Gmail return unrelated mail (seen live with 3 BCI names).
2. `statements/discovery.py`
   - `STATEMENT_TERMS`: estado(s) de cuenta, EECC, cartola(s), resumen de cuenta/tarjeta,
     extracto(s), fatura, statement(s), e-statement, estatement, relevé/releve.
   - `gmail_queries(bank, months)`: the sender search (when the bank has known senders) plus
     a name search, `(<names>) (<terms>) has:attachment filename:pdf newer_than:<n>d`, so
     any bank is found without a catalog entry.
   - The classifier is told the bank, the wider word list, that a locked or generically
     named PDF still counts, and to answer "other" for another bank's statement.
   - The fallback check reads the subject and the PDF names.
3. `statements/service.py`: `discover` runs the searches together, merges by message id,
   and reads the full message (`get_message`) when a search result has no attachment list or
   no body, so the PDF and the password hint are never lost.

## Verified

- New queries run on Bryan's Gmail (6 months): BCI sender search 6, BCI name search 6,
  Falabella sender search 11 (5 cartolas + 6 CMR), Falabella name search 11.
- Backend tests: new `tests/test_statement_discovery.py`; the existing statement and
  onboarding tests pass.

## Follow-up (not in this PR)

- Banco Falabella sends two statement kinds with **different passwords** (cartola: RUT with
  check digit; CMR: RUT without). The app keeps one password per bank, so after onboarding
  only the last one entered is stored.

## Round 2: a full year, no count limit (Bryan, 2026-11-29)

Bryan asked that discovery keep every statement it finds, with one limit only: emails
from the last year.

- `BELO_ONBOARDING__STATEMENT_MONTHS` defaults to 12 (it was 6; the max stays 12). The
  `.env.example` and the shared env template say 12 too. A deployed `.env` that still sets
  6 must be changed by hand.
- The window is a calendar date, `after:YYYY/MM/DD`, the same day 12 months ago
  (`discovery.window_start`), instead of `newer_than:<months × 31>d` (which reached 372 days).
- `GmailService.search` reads every result page (`nextPageToken`), so no search stops at
  50 results. Pages are 100 messages; a repeated token ends the loop.
- The Gmail path never goes through the upload cap (24 PDFs), which only applies to files
  the user uploads.

Verified on Bryan's Gmail (window from 2025/11/29): BCI 12 statements, Falabella 23
(cartolas and CMR), so 35 statements for his two banks, all kept.
