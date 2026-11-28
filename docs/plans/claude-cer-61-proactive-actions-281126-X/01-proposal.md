# Proactive actions: the daily advisor (CER-61)

## Overview

**Request**: Give the agent a scheduled process that scans the user's transactions, raises things a good advisor would notice, and offers an action for each one that Belo can actually perform.

**Created**: 2026-11-28

**Linear**: CER-61 · approach A chosen by Bryan (in-process scheduler plus "Scan now", suggestions only)

**Builds on**: [Wave 0 foundation](../claude-wave0-foundation-281126-X/01-proposal.md) (`AccountsClient.transactions`, `DomainEventType.SUGGESTION_CREATED`)

## What

1. **Detectors.** Four pure functions in `modules/advisor/detectors.py` read the last 60 days of history, balances and cards:
    - `duplicate_charge`: the same counterparty and amount twice within 24 hours (the seeded Netflix double charge).
    - `unknown_merchant`: a first-time counterparty in the last 7 days whose category is unknown or whose amount is at least 3x the typical payment in that currency (the seeded `QPX*DIGITAL SVCS 7781`, 189 USD).
    - `upcoming_bill`: a monthly charge (gaps of 25 to 35 days) whose next date falls in the next 7 days. If the account cannot cover it the suggestion is a high-severity warning; otherwise it offers to pay it.
    - `subscriptions_review`: three or more monthly subscriptions in one currency, with the monthly total.
2. **Suggestions table.** `suggestions` in the product DB stores the insight, the proposed action, the evidence (transaction ids) and a status (`open`, `accepted`, `dismissed`). A unique `(owner_id, fingerprint)` makes every rescan idempotent, and a dismissed finding is never raised again.
3. **Scheduler.** APScheduler runs `scan_everyone` once a day (12:00 UTC by default, 9 AM in Buenos Aires) inside the API process. A Postgres advisory lock lets only one replica run it.
4. **Scan now.** `POST /advisor/scan` runs the same scan for the signed-in user, so the demo does not wait for the daily slot.
5. **Accept or dismiss.** `POST /advisor/suggestions/{id}/accept` runs the proposed action; `/dismiss` closes it. Each new suggestion publishes `suggestion.created` on the event bus, so the CER-65 inbox, CER-63 audit and CER-66 webhooks receive it without new code here.

## Rule: the advisor never acts on its own

Detectors only write suggestions. An action runs only when the owner accepts it:

| Action | What accepting does |
|---|---|
| `freeze_card` | Freezes the card through `CardsClient` (the user asked for it). |
| `agent_run` | Starts a normal agent run with the stored instruction. The payment goes through the rules engine and can still need approval. |
| `acknowledge` | Marks the suggestion accepted. Nothing else happens. |

If the action fails, the suggestion goes back to `open`.

## Why

The challenge asks for an agent that is useful without being reckless. Deterministic detectors give the same findings on every run, which makes the demo reliable and every suggestion explainable from its evidence. Routing payments through an agent run keeps one path for money movement, with rules, approvals and the ledger.

## Impact

- New module `advisor` (detectors, repository, scheduler, service), contracts, client and router.
- One migration on top of `a7de24029204` (the product head after CER-62, 64, 66 and 63 merged). Merge order is 64, 62, 66, 63, 61, 65, so `down_revision` is rebased onto the latest head before merge.
- `AuthClient.list_user_ids` is added so the scheduled job knows whom to scan.
- One new dependency: `apscheduler>=3.11,<4`.

## Out of scope

- LLM-written insights. The text is templated; a later issue can ask Claude to rephrase it.
- Nothing else. After CER-65 merged, this issue also plugs `AdvisorClient` into the inbox as its `SuggestionSource` and adds the console UI: a "Scan now" button and a suggestion thread with Accept and Dismiss. See [EVIDENCE.md](EVIDENCE.md).
