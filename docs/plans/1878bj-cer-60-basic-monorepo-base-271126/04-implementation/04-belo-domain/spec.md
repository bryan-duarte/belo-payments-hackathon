# Belo domain

| | |
|---|---|
| **What changes** | The backend gets a simulated Belo bank, balances, cards, a versioned user policy, a deterministic rules engine and an operations ledger with human approval. |
| **Who notices** | The agent (through tools in module 05) and the console user (approvals, rules). |
| **Files** | ~38 new · 2 edited · 0 deleted |
| **Depends on** | [Platform modules](../03-platform-modules/spec.md) |

## Today → Proposed

**Today.** There are no accounts, no rules and no record of money movement.

**Proposed.** The demo user has seeded ARS, USD and USDC accounts and one card. `PaymentsClient.request_payment(...)` evaluates the active policy. It then executes, waits for approval or blocks. Every outcome writes an append-only decision with a plain explanation.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/modules/belo_gateway/port.py` | `NEW` | `+18` | `BeloBackend` Protocol. The seam for the real Belo MCP/API. |
| `backend/modules/belo_gateway/simulated.py` | `NEW` | `~+140` | `SimulatedBeloBackend` on the `sim_accounts`, `sim_cards` and `sim_transfers` tables. |
| `backend/modules/belo_gateway/{models,errors,__init__}.py` | `NEW` | `~+70` | ORM rows · `InsufficientFundsError`, `AccountNotFoundError`. |
| `backend/contracts/belo.py` · `backend/clients/belo_gateway.py` | `NEW` | `~+70` | `BeloAccount`, `BeloCard`, `TransferOrder`, `TransferReceipt` · `BeloGatewayClient`. |
| `backend/scripts/seed_demo_bank.py` | `NEW` | `~+50` | Seeds the accounts, the card and the default policy for the demo user. |
| `backend/modules/accounts/*` | `NEW` | `~+45` | `AccountsService.balances`, `balance`. Uses `BeloGatewayClient`. |
| `backend/contracts/accounts.py` · `backend/clients/accounts.py` | `NEW` | `~+30` | `AccountBalance` · `AccountsClient`. |
| `backend/modules/cards/*` | `NEW` | `~+50` | `CardsService.list`, `freeze`, `unfreeze`. Uses `BeloGatewayClient`. |
| `backend/contracts/cards.py` · `backend/clients/cards.py` | `NEW` | `~+30` | `CardView` · `CardsClient`. |
| `backend/modules/policy/rules.py` | `NEW` | `+50` | Pure rules P01–P07 and `decide`. |
| `backend/modules/policy/{service,repository,models,errors,__init__}.py` | `NEW` | `~+150` | Versioned `agent_policies` table · `active`, `update`, `evaluate`. |
| `backend/contracts/policy.py` · `backend/clients/policy.py` | `NEW` | `~+90` | See Contracts · `PolicyClient`. |
| `backend/modules/payments/service.py` | `NEW` | `+46` | `request_payment`, `approve`, `reject`, `list_operations`. |
| `backend/modules/payments/explain.py` | `NEW` | `~+50` | Port `explain(verdict, results, request) -> str`. |
| `backend/modules/payments/{repository,models,errors,__init__}.py` | `NEW` | `~+170` | `operations`, `operation_decisions` (append-only) · CAS status updates. |
| `backend/contracts/payments.py` · `backend/clients/payments.py` | `NEW` | `~+80` | See Contracts · `PaymentsClient`. |
| `backend/container.py` | `EDIT` | `~+30` | Builds the five domain services. Order: gateway → accounts, cards, policy → payments. |
| `backend/api/app.py` | `EDIT` | `~+4` | Maps `OperationNotFoundError` → 404, `OperationStateError` → 409. |

## Steps

> [!WARNING]
> Follow the native CLI rule of [the proposal](../../01-proposal.md#rule-native-cli-first-mandatory). Create projects, dependencies and migrations with their CLI, never by hand.


### Unit 1 — `feat(belo-gateway): add belo backend port and simulated bank`

- [ ] **1. Define the `BeloBackend` Protocol and contracts.** Follow the Changes and Contracts sections.
    - *Done when* `pnpm lint` passes with the Protocol and the empty adapter.
- [ ] **2. Implement `SimulatedBeloBackend`.** Generate the `sim_*` tables with `uv run alembic -n product revision --autogenerate -m "add simulated bank"`. `transfer` debits the account and inserts a `sim_transfers` row in one transaction with `SELECT ... FOR UPDATE`.
    - *Done when* a transfer larger than the balance raises `InsufficientFundsError` and changes nothing.
- [ ] **3. Add the seed script.** The demo user gets `ARS 250000`, `USD 300` and `USDC 150` accounts, plus one active card.
    - *Done when* `uv run python -m scripts.seed_demo_bank` runs twice with no duplicate rows.

### Unit 2 — `feat(accounts): add balances module`

- [ ] **4. Write the `accounts` module.** Map `BeloAccount` to `AccountBalance`. Hide the internal account IDs of the gateway behind stable `account_id` strings.
    - *Done when* `AccountsClient.balances(owner)` returns three balances for the demo user.

### Unit 3 — `feat(cards): add card list and freeze module`

- [ ] **5. Write the `cards` module.** `freeze` and `unfreeze` are idempotent.
    - *Done when* freezing a frozen card returns the card with no error.

### Unit 4 — `feat(policy): add versioned agent policy and deterministic rules`

- [ ] **6. Write the policy storage.** Generate the table with `uv run alembic -n product revision --autogenerate -m "add agent policies"`. `update` deactivates the current row and inserts version `n + 1` in one transaction.
    - *Done when* two updates give versions 2 and 3, and `active` returns version 3.
- [ ] **7. Write `rules.py`.** Implement P01–P07 as pure functions. `_safe` turns an exception inside a rule into `REVIEW`.
    - *Done when* a 500 USD request with the default policy returns `BLOCK` from P04, and a 60 USD request returns `REVIEW` from P06.

> [!WARNING]
> Keep `rules.py` free of I/O and of the current time. Pass `month_spent` and `balance` in the `DecisionInput`. The rules then stay deterministic and the decision is reproducible from the ledger.

### Unit 5 — `feat(payments): add operations ledger with approval flow`

- [ ] **8. Write the payments tables and repository.** Generate the tables with `uv run alembic -n product revision --autogenerate -m "add operations ledger"`. `operation_decisions` is insert-only. Status changes use `UPDATE ... WHERE status = :expected`.
    - *Done when* a second concurrent `approve` on the same operation raises `OperationStateError`.
- [ ] **9. Write `PaymentsService.request_payment`.** Build `DecisionInput`, call `PolicyClient.evaluate`, then act on the verdict. Write one decision with `explain(...)`.
    - *Done when* `EXECUTE` debits the simulated account, `REVIEW` leaves `PENDING_APPROVAL` and `BLOCK` leaves `BLOCKED`.
- [ ] **10. Write `approve` and `reject`.** `approve` re-evaluates with fresh balance and budget, and waives only `REVIEW` effects.
    - *Done when* approving a `REVIEW` operation executes it, and a balance that fell in the meantime gives `BLOCKED`.

> [!WARNING]
> Turn `InsufficientFundsError` during execution into a `BLOCK` decision with actor `SYSTEM`. Never leave an operation in `EXECUTING`.

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/belo_gateway/port.py`

```diff
--- /dev/null
+++ b/backend/modules/belo_gateway/port.py
@@ -0,0 +1,18 @@
+from typing import Protocol
+from uuid import UUID
+
+from contracts.belo import BeloAccount, BeloCard, TransferOrder, TransferReceipt
+
+
+class BeloBackend(Protocol):
+    """Belo products for one user. Simulated today; Belo MCP/API later."""
+
+    async def list_accounts(self, owner_id: UUID) -> list[BeloAccount]: ...
+
+    async def get_account(self, owner_id: UUID, account_id: str) -> BeloAccount: ...
+
+    async def transfer(self, owner_id: UUID, order: TransferOrder) -> TransferReceipt: ...
+
+    async def list_cards(self, owner_id: UUID) -> list[BeloCard]: ...
+
+    async def set_card_frozen(self, owner_id: UUID, card_id: str, frozen: bool) -> BeloCard: ...
```

> [!DECISION]
> The Protocol speaks in contracts only. A later `BeloMcpBackend` wraps the Belo MCP tools behind the same five methods. `accounts`, `cards` and `payments` then stay unchanged.

### `backend/modules/policy/rules.py`

```diff
--- /dev/null
+++ b/backend/modules/policy/rules.py
@@ -0,0 +1,50 @@
+Rule = Callable[[DecisionInput], RuleResult]
+
+
+def operation_allowed(ctx: DecisionInput) -> RuleResult:
+    allowed = ctx.request.kind in ctx.policy.allowed_operations
+    return _result("P01", "operation_allowed", allowed, RuleEffect.BLOCK,
+                   f"{ctx.request.kind} is not allowed for the agent")
+
+
+def currency_configured(ctx: DecisionInput) -> RuleResult:
+    configured = ctx.request.amount.currency in ctx.policy.limits
+    return _result("P02", "currency_configured", configured, RuleEffect.BLOCK,
+                   f"no limits set for {ctx.request.amount.currency}")
+
+
+def hard_cap(ctx: DecisionInput) -> RuleResult:
+    limits = ctx.policy.limits[ctx.request.amount.currency]
+    within = ctx.request.amount.amount <= limits.per_operation_max
+    return _result("P04", "hard_cap", within, RuleEffect.BLOCK,
+                   f"over the {limits.per_operation_max} cap per operation")
+
+
+def auto_approve_limit(ctx: DecisionInput) -> RuleResult:
+    limits = ctx.policy.limits[ctx.request.amount.currency]
+    within = ctx.request.amount.amount <= limits.auto_approve_max
+    return _result("P06", "auto_approve_limit", within, RuleEffect.REVIEW,
+                   f"over {limits.auto_approve_max}, needs your approval")
+
+
+def monthly_budget(ctx: DecisionInput) -> RuleResult:
+    limits = ctx.policy.limits[ctx.request.amount.currency]
+    within = ctx.month_spent + ctx.request.amount.amount <= limits.monthly_budget
+    return _result("P07", "monthly_budget", within, RuleEffect.REVIEW,
+                   f"exceeds the monthly budget of {limits.monthly_budget}")
+
+
+RULES: tuple[Rule, ...] = (
+    operation_allowed, currency_configured, counterparty_not_blocked,
+    hard_cap, sufficient_balance, auto_approve_limit, monthly_budget,
+)
+
+
+def decide(ctx: DecisionInput) -> RuleEvaluation:
+    results = [_safe(rule, ctx) for rule in _applicable(ctx)]
+    effective = [r for r in results if r.effect not in ctx.waived_effects]
+    if any(r.effect is RuleEffect.BLOCK for r in effective):
+        return RuleEvaluation(verdict=Verdict.BLOCK, results=results)
+    if any(r.effect is RuleEffect.REVIEW for r in effective):
+        return RuleEvaluation(verdict=Verdict.REVIEW, results=results)
+    return RuleEvaluation(verdict=Verdict.EXECUTE, results=results)
```

> [!DECISION]
> Over the auto-approve limit or over the monthly budget gives `REVIEW` ("ask when it goes over"). Over the hard cap, an insufficient balance, a blocked counterparty, or an unknown operation or currency gives `BLOCK`. A human approval never overrides a `BLOCK`.

> [!WARNING]
> `_applicable` skips P04–P07 when P02 fails. They read `policy.limits[currency]` and raise `KeyError` for an unconfigured currency.

### `backend/modules/payments/service.py`

```diff
--- /dev/null
+++ b/backend/modules/payments/service.py
@@ -0,0 +1,46 @@
+REVIEW_WAIVED_EFFECTS = frozenset({RuleEffect.REVIEW})
+
+
+class PaymentsService:
+    def __init__(self, repository, policy: PolicyClient, accounts: AccountsClient,
+                 gateway: BeloGatewayClient, realtime: RealtimeClient) -> None: ...
+
+    async def request_payment(self, request: PaymentRequest) -> OperationRecord:
+        operation = await self._repository.create(request)
+        return await self._evaluate_and_act(operation, DecisionActor.AGENT, waived=frozenset())
+
+    async def approve(self, owner_id: UUID, operation_id: UUID, note: str | None) -> OperationRecord:
+        operation = await self._repository.claim(
+            owner_id, operation_id, expected=OperationStatus.PENDING_APPROVAL,
+            target=OperationStatus.APPROVING,
+        )
+        return await self._evaluate_and_act(
+            operation, DecisionActor.HUMAN, waived=REVIEW_WAIVED_EFFECTS, note=note
+        )
+
+    async def reject(self, owner_id: UUID, operation_id: UUID, note: str | None) -> OperationRecord:
+        operation = await self._repository.claim(
+            owner_id, operation_id, expected=OperationStatus.PENDING_APPROVAL,
+            target=OperationStatus.REJECTED,
+        )
+        await self._record(operation, Verdict.BLOCK, [], DecisionActor.HUMAN, note,
+                           explanation=f"You rejected this payment. {note or ''}".strip())
+        return operation
+
+    async def _evaluate_and_act(self, operation, actor, waived, note=None) -> OperationRecord:
+        policy = await self._policy.active(operation.owner_id)
+        decision_input = DecisionInput(
+            request=operation.request,
+            policy=policy,
+            balance=await self._accounts.balance(operation.owner_id, operation.request.account_id),
+            month_spent=await self._repository.month_spent(
+                operation.owner_id, operation.request.amount.currency
+            ),
+            waived_effects=waived,
+        )
+        evaluation = await self._policy.evaluate(decision_input)
+        if evaluation.verdict is Verdict.EXECUTE:
+            return await self._execute(operation, evaluation, policy, actor, note)
+        status = (OperationStatus.PENDING_APPROVAL if evaluation.verdict is Verdict.REVIEW
+                  else OperationStatus.BLOCKED)
+        return await self._settle(operation, evaluation, policy, actor, note, status)
```

## Contracts

```python
# backend/contracts/policy.py
class OperationKind(StrEnum):
    PAYMENT = "payment"

class CurrencyLimits(StrictModel):
    per_operation_max: Decimal     # above → BLOCK
    auto_approve_max: Decimal      # above → REVIEW
    monthly_budget: Decimal        # month_spent + amount above → REVIEW

class AgentPolicy(StrictModel):
    id: UUID
    version: int
    allowed_operations: frozenset[OperationKind]
    limits: dict[Currency, CurrencyLimits]
    blocked_counterparties: frozenset[str]   # normalized lowercase names

DEFAULT_POLICY_LIMITS = {
    Currency.USD: CurrencyLimits(per_operation_max=Decimal("200"), auto_approve_max=Decimal("50"),
                                 monthly_budget=Decimal("150")),
    Currency.ARS: CurrencyLimits(per_operation_max=Decimal("200000"),
                                 auto_approve_max=Decimal("50000"),
                                 monthly_budget=Decimal("150000")),
}

class Verdict(StrEnum):    EXECUTE = "execute"; REVIEW = "review"; BLOCK = "block"
class RuleEffect(StrEnum): PASS = "pass"; REVIEW = "review"; BLOCK = "block"

class RuleResult(StrictModel):
    rule_id: str                    # "P01".."P07"
    name: str
    effect: RuleEffect
    reason: str                     # plain language, shown in the console

class RuleEvaluation(StrictModel):
    verdict: Verdict
    results: list[RuleResult]

class DecisionInput(StrictModel):
    request: "PaymentRequest"
    policy: AgentPolicy
    balance: Money
    month_spent: Decimal
    waived_effects: frozenset[RuleEffect] = frozenset()
```

```python
# backend/contracts/payments.py
class PaymentRequest(StrictModel):
    owner_id: UUID
    run_id: UUID | None             # None when a human creates it
    kind: OperationKind = OperationKind.PAYMENT
    account_id: str
    counterparty: str
    amount: Money
    reason: str                     # the agent's one-line why

class OperationStatus(StrEnum):
    PROPOSED = "proposed"; PENDING_APPROVAL = "pending_approval"; APPROVING = "approving"
    EXECUTED = "executed"; BLOCKED = "blocked"; REJECTED = "rejected"

class DecisionActor(StrEnum): AGENT = "agent"; HUMAN = "human"; SYSTEM = "system"

class DecisionRecord(StrictModel):
    id: UUID
    operation_id: UUID
    actor: DecisionActor
    verdict: Verdict
    rule_results: list[RuleResult]
    explanation: str                # "Paid 40 USD to Netflix: within your 50 USD auto-approve limit."
    policy_id: UUID | None
    policy_version: int | None
    note: str | None
    created_at: datetime

class OperationRecord(StrictModel):
    id: UUID
    owner_id: UUID
    run_id: UUID | None
    request: PaymentRequest
    status: OperationStatus
    transfer_id: str | None
    decisions: list[DecisionRecord]
    created_at: datetime

# backend/clients/payments.py
class PaymentsClient:
    async def request_payment(self, request: PaymentRequest) -> OperationRecord: ...
    async def approve(self, owner_id: UUID, operation_id: UUID, note: str | None) -> OperationRecord: ...
    async def reject(self, owner_id: UUID, operation_id: UUID, note: str | None) -> OperationRecord: ...
    async def list_operations(self, owner_id: UUID, status: OperationStatus | None) -> list[OperationRecord]: ...
    async def get_operation(self, owner_id: UUID, operation_id: UUID) -> OperationRecord: ...
```

```mermaid
stateDiagram-v2
  [*] --> PROPOSED
  PROPOSED --> EXECUTED: EXECUTE
  PROPOSED --> PENDING_APPROVAL: REVIEW
  PROPOSED --> BLOCKED: BLOCK
  PENDING_APPROVAL --> APPROVING: human approve (CAS)
  PENDING_APPROVAL --> REJECTED: human reject (CAS)
  APPROVING --> EXECUTED: re-evaluated EXECUTE
  APPROVING --> BLOCKED: re-evaluated BLOCK
```
