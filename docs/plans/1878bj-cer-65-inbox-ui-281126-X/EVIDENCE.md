# CER-65 screenshot evidence

Captured with Playwright against the real API and Postgres (`BELO_REALTIME__BACKEND=postgres`, `BELO_DEMO__OPEN_SIGNUP=true`) on 2026-11-28. The agent was a slow scripted model, because there was no Anthropic key in that environment.

## 1. Judges' login: @nickname with the banner

![Nickname login with the judges banner](images/login-judges.png)

## 2. A live run after a steer

Shows the "Steer" bubble, Stop and Steer, and the audit panel.

![Running agent after a steer](images/inbox-running-steer.png)

## 3. The approval lands in "Needs you" while the run is still working

The agent read the steer before its next step.

![Approval item and live thread](images/inbox-approval-while-running.png)

## 4. Approved from the thread

The operation shows Paid, and USD drops from 300.00 to 220.00.

![Approved payment, balance updated](images/inbox-approved-paid.png)

## 5. A run stopped by the user

![Stopped run thread](images/inbox-stopped.png)

## 6. Mobile, 390 px wide, with no horizontal scroll

![Inbox on mobile](images/inbox-mobile.png)
