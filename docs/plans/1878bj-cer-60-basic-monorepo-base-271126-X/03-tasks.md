# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI for every project, dependency and migration: `pnpm create next-app`, `uv init`, `uv add`, `uv run alembic revision --autogenerate`. See [the rule](01-proposal.md#rule-native-cli-first-mandatory).

### [Monorepo bootstrap](04-implementation/01-monorepo-bootstrap/spec.md)
- [x] Initialize git
- [x] Create the workspace with pnpm
- [x] Create `.gitignore` and `.env.example`
- [x] **Commit.** `chore(repo): initialize pnpm turbo workspace` ← after steps 1-3
- [x] Add `docker-compose.yml`
- [x] **Commit.** `build(compose): add product and agent postgres services` ← after step 4

### [Backend foundation](04-implementation/02-backend-foundation/spec.md)
- [x] Create the uv project with the uv CLI
- [x] Write `core/config.py`
- [x] Port logging, background and agents helpers
- [x] Create the API shell
- [x] **Commit.** `build(backend): scaffold fastapi app with nested settings` ← after steps 1-4
- [x] Port `core/db/`
- [x] Configure Alembic with its CLI
- [x] Port the Dockerfile and the entrypoint
- [x] **Commit.** `feat(core): add async db pools and dual alembic chains` ← after steps 5-7
- [x] Add the import-linter contracts
- [x] **Commit.** `build(backend): enforce layer rules with import-linter` ← after step 8

### [Platform modules](04-implementation/03-platform-modules/spec.md)
- [x] Port the `auth` module
- [x] Add the router, deps and seed script
- [x] **Commit.** `feat(auth): port jwt login with seeded demo user` ← after steps 1-2
- [x] Write `LlmGatewayService`
- [x] Port the prompt registry
- [x] **Commit.** `feat(llm): add anthropic gateway and prompt registry` ← after steps 3-4
- [x] Port `GuardrailsService`
- [x] Write `OpenAIDecisionsBackend`
- [x] Select the backend in `container.py`
- [x] **Commit.** `feat(guardrails): add openai decisions backend` ← after steps 5-7
- [x] Write the `realtime` module
- [x] **Commit.** `feat(realtime): add in-process sse event stream` ← after step 8
- [x] Write the `memory` stub
- [x] **Commit.** `feat(memory): add no-op memory facade` ← after step 9

### [Belo domain](04-implementation/04-belo-domain/spec.md)
- [x] Define the `BeloBackend` Protocol and contracts
- [x] Implement `SimulatedBeloBackend`
- [x] Add the seed script
- [x] **Commit.** `feat(belo-gateway): add belo backend port and simulated bank` ← after steps 1-3
- [x] Write the `accounts` module
- [x] **Commit.** `feat(accounts): add balances module` ← after step 4
- [x] Write the `cards` module
- [x] **Commit.** `feat(cards): add card list and freeze module` ← after step 5
- [x] Write the policy storage
- [x] Write `rules.py`
- [x] **Commit.** `feat(policy): add versioned agent policy and deterministic rules` ← after steps 6-7
- [x] Write the payments tables and repository
- [x] Write `PaymentsService.request_payment`
- [x] Write `approve` and `reject`
- [x] **Commit.** `feat(payments): add operations ledger with approval flow` ← after steps 8-10

### [Agent core](04-implementation/05-agent-core/spec.md)
- [x] Create the `agent_runs` and `agent_run_events` tables
- [x] Port `RunEventRecorder`
- [x] Add `sweep_orphans`
- [x] **Commit.** `feat(agent): add run persistence and event recorder` ← after steps 1-3
- [x] Port the agent builder
- [x] Write `BeloAgentTools`
- [x] Write the prompt
- [x] Write the runner and `AgentService.start_run`
- [x] **Commit.** `feat(agent): add belo deep agent with payment tools` ← after steps 4-7
- [x] Add the routers
- [x] Add the SSE route
- [x] **Commit.** `feat(api): expose runs, approvals, policy, accounts and cards` ← after steps 8-9

### [Console shell](04-implementation/06-console-shell/spec.md)
- [x] Create the Next.js app with its CLI
- [x] Port `ConsoleShell`, `api.ts` and the login page
- [x] **Commit.** `feat(console): scaffold next.js shell with login` ← after steps 1-2
- [x] Write `useRunStream`
- [x] Write the runs pages
- [x] **Commit.** `feat(console): add runs pages with live event stream` ← after steps 3-4
- [x] Write the approvals page
- [x] Write the rules page
- [x] **Commit.** `feat(console): add approvals and rules pages` ← after steps 5-6

### Post-Implementation Quality Gate
- [x] Run a two-subagent quality pass over the recently-applied change:
  - [x] **Bug sweep** — launch a subagent to search the modified code for possible bugs, issues, and inconsistencies (logic errors, edge cases, broken contracts, dead code, regressions). Report concrete findings as `file:line` references.
  - [x] **Polish** — launch a subagent that improves code quality by invoking the `codebase-change` skill and applying the polish DIRECTLY to the changed files: delete unnecessary comments, make the code self-explanatory, give every variable an obvious purpose, maximize readability and maintainability, and remove unnecessary complexity. Resolve any real issues the bug sweep surfaced.
- [x] **Commit the gate's changes.** `fix: {subject}` for bug fixes, `refactor: {subject}` for polish.

## Task Order

```mermaid
flowchart LR
  M1[01 Bootstrap] --> M2[02 Backend foundation]
  M2 --> M3[03 Platform modules]
  M3 --> M4[04 Belo domain]
  M4 --> M5[05 Agent core]
  M5 --> M6[06 Console shell]
  M6 --> QG[Quality gate]
```

The modules form a strict chain. Each module needs the clients and tables of the module before it.

## Implementation notes (2026-11-27)

Built in worktree `.worktrees/1878bj-cer-60-basic-monorepo-base-271126/belo-payments-hackathon` on branch `1878bj/cer-60-basic` (off `main`, which holds only this plan).

Deviations from the plan, and why:
- **Biome instead of ESLint** for the frontend (`create-next-app --biome`), so the Biome closing gate applies. Root `pnpm check` / `pnpm check:ci` run Biome (frontend) and ruff + import-linter (backend) through turbo.
- **import-linter**: `container` is a module, not a package, so it is not a root package. `unmatched_ignore_imports_alerting = "warn"`; `include_external_packages` sits at the top level.
- **`DecisionInput` lives in `contracts/payments.py`**, not `contracts/policy.py`, to avoid a circular import with `PaymentRequest`.
- **Errors as state across modules**: `BeloGatewayClient.transfer` returns a `TransferResult`, and `AccountsClient.find_balance` returns `None` for an unknown account, so `payments` never imports another module's errors.
- **Default policy is created lazily** by `policy.active()`, not by the seed script.
- **Stable account and card ids** (`usd-main`, `card-1`) are stored in the simulated bank, so UUIDs never reach the agent.
- **Realtime `subscribe()` registers right away** and returns a `Subscription`, so the SSE route can subscribe before it replays stored events.
- **Quality gate fixes**: an `EXECUTING` status plus `asyncio.shield` around decide-and-pay, a per-owner `pg_advisory_lock`, and a startup reconciler for half-finished operations. Approval waives only P06/P07. Event writes are serialized per run. The orphan sweep writes `run_finished`. Timestamps are `timestamptz`.
- **Next 16**: a `(console)` route group with URL hooks inside local `<Suspense>`, and the root redirect moved to `next.config.ts`.
- The compose ports can be overridden (`BELO_PRODUCT_DB_PORT`, `BELO_AGENT_DB_PORT`); the defaults are unchanged.

Not verified live: there were no Anthropic or OpenAI keys. The agent flow was tested with a scripted chat model on the real deepagents graph, and the guardrail backend was tested against a mocked HTTP transport.
