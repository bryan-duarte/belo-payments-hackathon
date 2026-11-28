# Advisor cleanup and merged transactions

| | |
|---|---|
| **What changes** | The advisor stops sending "Pay X now" for subscriptions. The account history also returns the statement transactions, so the advisor and the risk rules see the real banking. |
| **Who notices** | The user sees no "Pay Netflix now" suggestion, and the duplicate-charge detector now covers the card statements. |
| **Files** | 0 new · 8 edited · 0 deleted |
| **Depends on** | [Statement pipeline](../04-statements/spec.md) |

## Today → Proposed

**Today.** `detect_upcoming_bills` treats every monthly charge as a bill. The seeded Netflix, Spotify, iCloud and Megatlon charges therefore get an "I can pay it now" suggestion. `accounts.transactions` reads only the Belo history.

**Proposed.** `detect_upcoming_bills` skips the charges with `category == "subscriptions"`. The calendar shows subscriptions as information only. `AccountsService.transactions` returns the Belo rows plus the statement rows. The statement rows have account ids `stmt:{bank}:{last4}` and no balance.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/modules/advisor/detectors.py` | `EDIT` | `+1 −0` | Skip the subscriptions in `detect_upcoming_bills`. |
| `backend/contracts/belo.py` | `EDIT` | `+1 −1` | `BeloTransaction.balance_after: Decimal \| None`. |
| `backend/modules/accounts/service.py` | `EDIT` | `+28 −3` | Take `StatementsClient`. Merge and sort the rows. |
| `backend/container.py` | `EDIT` | `~+2 −1` | Build `StatementsClient` before `AccountsClient`. Pass it. |
| `frontend/src/app/(console)/runs/page.tsx` | `EDIT` | `~+2 −2` | Change the "Pay 40 USD to Netflix" example to a utility bill. |
| `frontend/src/components/inbox/AskAgent.tsx` | `EDIT` | `~+1 −1` | Change the "Pay 80 USD to Netflix" example to a utility bill. |
| `frontend/src/lib/types.ts` | `EDIT` | `~+1 −1` | `balance_after: string \| null`. |
| `backend/tests/test_advisor.py` | `EDIT` | `~+2 −3` | Update the Megatlon assertion (see the warning). |

## What the user sees

```text
BEFORE (inbox, suggestions)            AFTER
┌──────────────────────────────┐       ┌──────────────────────────────┐
│ Netflix (15.99 USD) is due   │       │ 3 subscriptions cost you     │
│ in 6 days                    │       │ 30.97 USD a month            │
│ ( Pay 15.99 USD now )        │       │ ( Got it )                   │
└──────────────────────────────┘       └──────────────────────────────┘
A subscription offered as a bill      Subscriptions live on the calendar
```

## Steps

### Unit 1 — `fix(advisor): stop offering to pay subscriptions as bills`

- [ ] **1. Skip the subscriptions.** Add the category check in `detect_upcoming_bills`.
    - *Done when* a manual scan on the demo seed creates no `upcoming_bill` suggestion for Netflix, Spotify, iCloud or Megatlon.
- [ ] **2. Change the UI examples.** Replace the "Pay … to Netflix" placeholders in `runs/page.tsx` and `AskAgent.tsx` with "Pay the 25 USD Edesur bill". Keep the memory examples on `memories/page.tsx`, because they describe a preference, not a payment.
    - *Done when* `grep -rn "to Netflix" frontend/src` returns nothing.

> [!WARNING]
> Update the assertion in `tests/test_advisor.py` in the same commit. It checks for `"Pay 32,000.00 ARS to Megatlon"`, and Megatlon is a subscription. Assert that no `upcoming_bill` suggestion names Megatlon. Without this change the suite fails.

### Unit 2 — `feat(accounts): include statement transactions in the account history`

- [ ] **3. Make the balance optional.** Change `BeloTransaction.balance_after` to `Decimal | None` and the frontend type to `string | null`.
    - *Done when* the history page still renders the Belo rows with a balance.
- [ ] **4. Merge the rows.** `AccountsService.transactions(owner_id, days)` gathers both sources with `asyncio.gather`. It maps each statement row to a `BeloTransaction` and sorts by `executed_at`.
    - *Done when* `GET /accounts/transactions?days=60` holds both the Belo rows and the statement rows.

> [!WARNING]
> Check the risk score after the merge. `modules/policy/risk.py` reads this history for "new counterparty", "amount spike" and "velocity". Many statement debits in one day can raise the velocity score of a Belo payment. If the demo payments start to go to REVIEW, filter `stmt:` rows out of the velocity signal only.

> [!WARNING]
> Keep `find_balance` and `balances` on the Belo gateway only. A `stmt:` account has no balance and must never pay.

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/advisor/detectors.py`

```diff
--- a/backend/modules/advisor/detectors.py
+++ b/backend/modules/advisor/detectors.py
@@ -110,7 +110,8 @@ def detect_upcoming_bills(context: ScanContext) -> list[SuggestionDraft]:
     horizon = context.now + timedelta(days=context.tuning.upcoming_bill_days)
     return [
         _upcoming_bill_draft(context, charge)
         for charge in recurring_charges(context)
         if context.now < charge.next_due <= horizon
+        and charge.category != SUBSCRIPTIONS_CATEGORY
     ]
```

### `backend/contracts/belo.py`

```diff
--- a/backend/contracts/belo.py
+++ b/backend/contracts/belo.py
@@ -49,4 +49,4 @@ class BeloTransaction(StrictModel):
     amount: Money
     category: str | None
-    balance_after: Decimal
+    balance_after: Decimal | None
     executed_at: datetime
```

### `backend/modules/accounts/service.py`

```diff
--- a/backend/modules/accounts/service.py
+++ b/backend/modules/accounts/service.py
@@ -1,21 +1,45 @@
-from datetime import UTC, datetime, timedelta
+import asyncio
+from datetime import UTC, datetime, time, timedelta
 from uuid import UUID
 
 from clients.belo_gateway import BeloGatewayClient
+from clients.statements import StatementsClient
 from contracts.accounts import AccountBalance
 from contracts.belo import BeloAccount, BeloTransaction
 from contracts.money import Money
+from contracts.statements import StatementTransaction
+
+STATEMENT_ACCOUNT_PREFIX = "stmt"
+STATEMENT_ROW_TIME = time(12, 0, tzinfo=UTC)
 
 
 class AccountsService:
-    def __init__(self, gateway: BeloGatewayClient) -> None:
+    def __init__(self, gateway: BeloGatewayClient, statements: StatementsClient) -> None:
         self._gateway = gateway
+        self._statements = statements
@@ -18,4 +42,23 @@ class AccountsService:
     async def transactions(self, owner_id: UUID, days: int) -> list[BeloTransaction]:
         since = datetime.now(UTC) - timedelta(days=days)
-        return await self._gateway.list_transactions(owner_id, since)
+        belo_rows, statement_rows = await asyncio.gather(
+            self._gateway.list_transactions(owner_id, since),
+            self._statements.transactions_since(owner_id, since.date()),
+        )
+        merged = [*belo_rows, *(_from_statement(row) for row in statement_rows)]
+        return sorted(merged, key=lambda transaction: transaction.executed_at)
+
+
+def _from_statement(row: StatementTransaction) -> BeloTransaction:
+    return BeloTransaction(
+        transaction_id=f"{STATEMENT_ACCOUNT_PREFIX}:{row.id}",
+        account_id=f"{STATEMENT_ACCOUNT_PREFIX}:{row.bank_slug}:{row.card_last4 or 'na'}",
+        counterparty=row.description,
+        direction=row.direction,
+        amount=row.amount,
+        category=None,
+        balance_after=None,
+        executed_at=datetime.combine(row.posted_at, STATEMENT_ROW_TIME),
+    )
```

> [!DECISION]
> The statement rows keep `category=None`. The advisor's `unknown_merchant` detector fires only for `category == "unknown"`, so the statement rows do not flood it. The detector still fires on a new merchant with an unusual amount.

## References

| Source | Path | Use it for |
|---|---|---|
| This repo | `backend/modules/advisor/detectors.py` (`detect_subscriptions_review`, `SUBSCRIPTIONS_CATEGORY`) | The subscription handling that already exists. |
| This repo | `backend/modules/policy/risk.py` | The history signals that the merge affects. |
| This repo | `docs/plans/claude-cer-61-proactive-actions-281126-X/` | The design of the advisor detectors. |
| Vera | `vera_work/subsystem-memory-gen-ai/src/services/llm/attention_interpreter.py` | The rule "a reminder needs `commitment_kind=bill`". This is the root of the fix. |
