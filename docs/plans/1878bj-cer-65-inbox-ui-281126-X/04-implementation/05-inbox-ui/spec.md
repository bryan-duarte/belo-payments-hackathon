# Inbox UI

| | |
|---|---|
| **What changes** | The console opens on a three-pane inbox, Blinka style. |
| **Who notices** | The user and the judges. |
| **Files** | ~8 new · ~5 edited |
| **Depends on** | [Inbox API](../04-inbox-api/spec.md), [Judges access](../03-demo-access/spec.md) |

## What the user sees

```text
┌──────────┬───────────────────────────────────────────────────────────────────────────┐
│ ● Belo   │ Inbox   4 items · 1 needs you                         [ Ask the agent… ] │
│ @ada_l   ├──────────────┬──────────────┬──────────────┬────────────────────────────┤
│          │ NEEDS YOU 1  │ RUNNING 1    │ SUGGESTIONS 0│ BALANCES USD 300 · ARS …   │
│ Inbox  1 ├──────────────┴──────┬───────┴──────────────┴────────────────────────────┤
│ Runs     │ All · Needs you ·   │ "Pay 80 USD to Netflix"                ● Running   │
│ Approvals│ Running · Suggest.  │ ─ You  Pay 80 USD to Netflix                       │
│ Rules    │ ┌─────────────────┐ │ ─ Agent planned: read balances · read rules · pay  │
│          │ │! 80 USD Netflix │ │ ─ Read your balances ✓                             │
│          │ │  Needs approval │ │ ─ You (steer)  Use the ARS account instead         │
│          │ ├─────────────────┤ │ ─ Asked the rules engine to pay → REVIEW           │
│          │ │● Pay 80 USD …   │ │ ┌ 80.00 USD → Netflix  PENDING  [Approve][Reject] ┐│
│          │ │  Running · 12s  │ │ └─────────────────────────────────────────────────┘│
│          │ └─────────────────┘ │ [ Steer the agent… ]  [Send]  [■ Stop]             │
└──────────┴─────────────────────┴────────────────────────────────────────────────────┘
```

Login with open sign-up on:

```text
┌───────────────────────────────────────────┐
│ Belo Agent                                │
│ ┌ For the judges ───────────────────────┐ │
│ │ Pick an @nickname to get your own     │ │
│ │ account and simulated bank. This      │ │
│ │ shortcut only exists to make judging  │ │
│ │ quick; no real money moves.           │ │
│ └───────────────────────────────────────┘ │
│ @ [ ada_l            ]   [Enter]          │
│ Team member? Sign in with email           │
└───────────────────────────────────────────┘
```

## Steps

- [ ] **1. Data.** `types.ts`, `api.ts` (`inbox`, `stopRun`, `steerRun`, `authConfig`, `nicknameLogin`), `useInboxStream` (refetch on frame, reconnect with backoff).
- [ ] **2. Inbox page.** Metrics, filter tabs, list, `?item=` in the URL so a thread is linkable.
- [ ] **3. Thread.** Reuses `useRunStream` and the operation card. Stop and Steer show only while the run is live. Approve / Reject on approval items.
- [ ] **4. Login.** Nickname form + banner when `open_signup`; the email form stays one click away.

> [!NOTE]
> The thread view renders steer messages as user bubbles and `run_stopped` as a system line with the reason, so the audit reads like a conversation.
