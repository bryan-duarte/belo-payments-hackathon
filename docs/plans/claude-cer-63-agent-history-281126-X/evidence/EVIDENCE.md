# CER-63 screenshot evidence

Captured with Playwright (deviceScaleFactor 2) against the running backend and `next start`, signed in as the demo user, after a rules change and several payments.

## History page, chain verified

![History page with Chain verified badge](history-verified.png)

## A record opened

The `prev → hash` link, the raw event payload and the operation evidence (decisions, verdict, explanation).

![History record opened with payload and evidence](history-record-evidence.png)

## Tamper detection

As the Postgres superuser: disabled the append-only trigger, changed record #38's summary to "Paid 1.99 USD to Spotify", re-enabled the trigger. Verify catches it.

![History page with Chain broken at record 38](history-tampered.png)
