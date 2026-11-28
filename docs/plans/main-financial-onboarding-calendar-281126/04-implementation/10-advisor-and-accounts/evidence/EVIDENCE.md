# Advisor and accounts UI evidence

Captured on 2026-11-28 from the real console (`next dev`) against the local API and the compose Postgres. A new demo user entered with a nickname, so the bank got the new demo seed. Then "Scan now" ran the advisor on 43 transactions.

## 1. Inbox suggestions after a scan

The subscriptions show only in the "3 subscriptions cost you 30.97 USD a month" card. No Netflix, Spotify, iCloud or Megatlon card offers a payment.

![Inbox suggestions](01-inbox-suggestions.png)

## 2. A utility bill keeps the "Pay now" action

Edesur is a utility, so the advisor still offers to pay it. The "Ask the agent" example now names the Edesur bill.

![Edesur pay now](02-edesur-pay-now.png)

## 3. Runs page empty state

The example instruction is "Pay the 21,500 ARS Edesur bill".

![Runs empty state](03-runs-empty-state.png)

## 4. Inbox at phone width (390 px)

![Inbox on a phone](04-inbox-phone.png)
