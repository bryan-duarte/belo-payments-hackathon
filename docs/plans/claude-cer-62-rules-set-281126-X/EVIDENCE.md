# CER-62 screenshot evidence

Taken on 2026-11-28 against the local backend and `pnpm start`, on commit `1bf0bc2` plus the rounding fix.

## Approval card

A 140 USD payment to a new merchant, with agent confidence 0.55, waits for approval. P06 (auto-approve limit), P08 (daily limit), P10 (risk 0.65: new counterparty +0.35, 3.2x the 30-day average +0.30) and P11 (55% confidence, below the 70% minimum) ask for review. P10 lists all four signals with their weights.

![Approval card with risk signals](evidence/approval-risk-signals.png)

## Rules page

Saved version 2: a USD daily limit of 100, a Netflix limit of 20 USD, and sliders for the risk threshold (0.60) and the minimum agent confidence (70%).

![Rules page](evidence/rules-page.png)
