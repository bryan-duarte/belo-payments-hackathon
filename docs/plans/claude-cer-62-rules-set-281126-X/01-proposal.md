# Belo Agent: Rules set with risk score and agent confidence (CER-62)

## Overview

**Request**: Let the user set rules for what the agent may do: amounts and limits. When the agent is unsure, or the operation's risk score crosses a threshold the user configures, the operation needs a human approval.

**Created**: 2026-11-28

**Linear**: CER-62 · approach **A** (risk score + agent confidence) · branch `claude/project-thread-5yh4eq`

## What

The CER-60 rules engine already has P01 to P07: allowed operations, currency configured, blocked list, hard cap, balance, auto-approve limit and monthly budget. This plan adds four rules, all pure functions like the existing ones:

| Rule | Name | Effect when it fails | Input |
|---|---|---|---|
| P08 | `daily_limit` | REVIEW | Optional `daily_max` per currency, today's spend |
| P09 | `counterparty_limit` | REVIEW | Optional cap per counterparty and currency |
| P10 | `risk_score` | REVIEW | Score 0 to 1 from four named signals over 30 days of history |
| P11 | `agent_confidence` | REVIEW | `confidence` the agent passes to `request_payment` |

The risk score sums the weights of the signals that fire:

| Signal | Weight | Fires when |
|---|---|---|
| `new_counterparty` | 0.35 | No debit to this counterparty in the last 30 days |
| `amount_spike` | 0.30 (0.15 at 2x) | Amount is 3x or more the 30-day average debit in that currency (half weight from 2x) |
| `velocity` | 0.20 | 3 or more debits in the last 24 hours |
| `off_hours` | 0.15 | Requested between 00:00 and 06:00, Buenos Aires time |

A score at or above `risk.review_threshold` (default 0.60) gives REVIEW. A confidence below `risk.min_agent_confidence` (default 0.70) gives REVIEW. A new counterparty alone (0.35) passes; a new counterparty with a 3x amount (0.65) asks.

All four new rules are waivable: when the user approves, the payment re-runs with REVIEW waived, exactly like P06 and P07. BLOCK rules are never waived.

## Why

Option A keeps every REVIEW explainable in plain words, which is the challenge's transparency criterion. Each rule result lists every signal with its weight, and the operation's explanation repeats them ("Risk 0.65 is at or above your 0.60 threshold: first payment to QPX; 3.4x your 30-day average.").

## Impact

- Backend: `contracts/policy.py`, `contracts/payments.py`, `modules/policy/{rules,risk,models,repository,service}.py`, `modules/payments/{service,repository,models}.py`, `modules/agent/tools.py`, the agent prompt.
- One product migration: `agent_policies.risk`, `agent_policies.counterparty_limits` (JSONB with defaults) and `operations.agent_confidence` (nullable numeric). `daily_max` lives inside the existing `limits` JSONB and is optional, so old rows still load.
- Frontend: the rules page gets daily caps, counterparty caps and the risk sliders; rule results show the signals.
- No new dependency.

## Flow

```mermaid
flowchart LR
  A[Agent] -->|request_payment + confidence| P[PaymentsService]
  P -->|balance, month + day spend| D[DecisionInput]
  P -->|AccountsClient.transactions 30d| D
  D --> R[rules.decide P01-P11]
  R -->|any BLOCK| B[BLOCK]
  R -->|any REVIEW: caps, risk >= threshold, confidence < floor| Q[REVIEW]
  R -->|all pass| E[EXECUTE]
```

## Watch out

> [!WARNING]
> Keep the risk computation pure: `modules/policy/risk.py` takes the request, the history and `requested_at`. No clock or DB reads inside rules, so tests are deterministic.

> [!WARNING]
> `confidence` is required on the tool but optional on `PaymentRequest`. A request without it (not from the agent) skips P11, like P04 is skipped for an unconfigured currency.

> [!WARNING]
> Migration head on main is `bb237deca4e2`. Merge order is 64, 62, 66, 63, 61, 65: rebase `down_revision` onto the latest head before merging.
