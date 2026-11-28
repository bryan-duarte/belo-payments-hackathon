# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI for every project, dependency and migration: `pnpm create next-app`, `uv init`, `uv add`, `uv run alembic revision --autogenerate`. See [the rule](01-proposal.md#rule-native-cli-first-mandatory).

### [Monorepo bootstrap](04-implementation/01-monorepo-bootstrap/spec.md)
- [ ] Initialize git
- [ ] Create the workspace with pnpm
- [ ] Create `.gitignore` and `.env.example`
- [ ] **Commit.** `chore(repo): initialize pnpm turbo workspace` ← after steps 1-3
- [ ] Add `docker-compose.yml`
- [ ] **Commit.** `build(compose): add product and agent postgres services` ← after step 4

### [Backend foundation](04-implementation/02-backend-foundation/spec.md)
- [ ] Create the uv project with the uv CLI
- [ ] Write `core/config.py`
- [ ] Port logging, background and agents helpers
- [ ] Create the API shell
- [ ] **Commit.** `build(backend): scaffold fastapi app with nested settings` ← after steps 1-4
- [ ] Port `core/db/`
- [ ] Configure Alembic with its CLI
- [ ] Port the Dockerfile and the entrypoint
- [ ] **Commit.** `feat(core): add async db pools and dual alembic chains` ← after steps 5-7
- [ ] Add the import-linter contracts
- [ ] **Commit.** `build(backend): enforce layer rules with import-linter` ← after step 8

### [Platform modules](04-implementation/03-platform-modules/spec.md)
- [ ] Port the `auth` module
- [ ] Add the router, deps and seed script
- [ ] **Commit.** `feat(auth): port jwt login with seeded demo user` ← after steps 1-2
- [ ] Write `LlmGatewayService`
- [ ] Port the prompt registry
- [ ] **Commit.** `feat(llm): add anthropic gateway and prompt registry` ← after steps 3-4
- [ ] Port `GuardrailsService`
- [ ] Write `OpenAIDecisionsBackend`
- [ ] Select the backend in `container.py`
- [ ] **Commit.** `feat(guardrails): add openai decisions backend` ← after steps 5-7
- [ ] Write the `realtime` module
- [ ] **Commit.** `feat(realtime): add in-process sse event stream` ← after step 8
- [ ] Write the `memory` stub
- [ ] **Commit.** `feat(memory): add no-op memory facade` ← after step 9

### [Belo domain](04-implementation/04-belo-domain/spec.md)
- [ ] Define the `BeloBackend` Protocol and contracts
- [ ] Implement `SimulatedBeloBackend`
- [ ] Add the seed script
- [ ] **Commit.** `feat(belo-gateway): add belo backend port and simulated bank` ← after steps 1-3
- [ ] Write the `accounts` module
- [ ] **Commit.** `feat(accounts): add balances module` ← after step 4
- [ ] Write the `cards` module
- [ ] **Commit.** `feat(cards): add card list and freeze module` ← after step 5
- [ ] Write the policy storage
- [ ] Write `rules.py`
- [ ] **Commit.** `feat(policy): add versioned agent policy and deterministic rules` ← after steps 6-7
- [ ] Write the payments tables and repository
- [ ] Write `PaymentsService.request_payment`
- [ ] Write `approve` and `reject`
- [ ] **Commit.** `feat(payments): add operations ledger with approval flow` ← after steps 8-10

### [Agent core](04-implementation/05-agent-core/spec.md)
- [ ] Create the `agent_runs` and `agent_run_events` tables
- [ ] Port `RunEventRecorder`
- [ ] Add `sweep_orphans`
- [ ] **Commit.** `feat(agent): add run persistence and event recorder` ← after steps 1-3
- [ ] Port the agent builder
- [ ] Write `BeloAgentTools`
- [ ] Write the prompt
- [ ] Write the runner and `AgentService.start_run`
- [ ] **Commit.** `feat(agent): add belo deep agent with payment tools` ← after steps 4-7
- [ ] Add the routers
- [ ] Add the SSE route
- [ ] **Commit.** `feat(api): expose runs, approvals, policy, accounts and cards` ← after steps 8-9

### [Console shell](04-implementation/06-console-shell/spec.md)
- [ ] Create the Next.js app with its CLI
- [ ] Port `ConsoleShell`, `api.ts` and the login page
- [ ] **Commit.** `feat(console): scaffold next.js shell with login` ← after steps 1-2
- [ ] Write `useRunStream`
- [ ] Write the runs pages
- [ ] **Commit.** `feat(console): add runs pages with live event stream` ← after steps 3-4
- [ ] Write the approvals page
- [ ] Write the rules page
- [ ] **Commit.** `feat(console): add approvals and rules pages` ← after steps 5-6

### Post-Implementation Quality Gate
- [ ] Run a two-subagent quality pass over the recently-applied change:
  - [ ] **Bug sweep** — launch a subagent to search the modified code for possible bugs, issues, and inconsistencies (logic errors, edge cases, broken contracts, dead code, regressions). Report concrete findings as `file:line` references.
  - [ ] **Polish** — launch a subagent that improves code quality by invoking the `codebase-change` skill and applying the polish DIRECTLY to the changed files: delete unnecessary comments, make the code self-explanatory, give every variable an obvious purpose, maximize readability and maintainability, and remove unnecessary complexity. Resolve any real issues the bug sweep surfaced.
- [ ] **Commit the gate's changes.** `fix: {subject}` for bug fixes, `refactor: {subject}` for polish.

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
