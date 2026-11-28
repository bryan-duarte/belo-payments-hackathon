# CER-61 screenshot evidence

Captured with Playwright (1440x900 and 390x844, scale 2) against the real API and Postgres on 2026-11-28, with a freshly seeded demo user.

## 1. Inbox before any scan

![Inbox with the Scan now button](images/01-inbox-before-scan.png)

## 2. Scan now: five suggestions from 43 transactions

![Scan now results in the Suggestions filter](images/02-scan-now-results.png)

## 3. A suggestion thread: insight, evidence, the proposed action and Dismiss

![Unrecognized charge suggestion](images/03-suggestion-thread.png)

## 4. Accepted: the card is frozen

![Accepted suggestion, card frozen](images/04-accepted-card-frozen.png)

## 5. Dismissed: it will not be raised again

![Dismissed suggestion](images/05-dismissed.png)

## 6. Scanning again finds nothing new

![Rescan with nothing new](images/06-rescan-nothing-new.png)

## 7. Mobile: a pay-the-bill suggestion (starts an agent run under your rules)

![Mobile pay suggestion](images/07-mobile-pay-suggestion.png)
