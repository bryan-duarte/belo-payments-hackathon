# User Preferences & Decisions

## 👤 Configuration Preferences

- **Context Level**: Superficial
- **Participation Level**: Equilibrado
- **Detail Level**: Neutral

## 💬 Q&A and Rationale

### 🏷️ Scope

**Q:** How far does this first stage go?
**A:** Skeleton + hello-world.
**Decision:** Create all layers, module facades, wiring, config, DB and migrations. Add one end-to-end agent run over simulated Belo tools. Keep business logic minimal.
**Rejected:** An empty skeleton does not prove the layers work together. A full port is too large for one issue.

**Q:** Which parts of the monorepo does this stage create?
**A:** Backend + frontend shell.
**Decision:** Use a pnpm + turbo workspace with `backend/` (FastAPI) and `frontend/` (a Next.js console shell). Infra comes in a later issue.
**Rejected:** Terraform now adds AWS cost and review time before the demo flow exists.

**Q:** Which end-to-end operation does the hello-world run prove?
**A:** Pay within budget or ask.
**Decision:** The agent requests a payment. The rules engine returns `EXECUTE`, `REVIEW` or `BLOCK`. A `REVIEW` waits for a human approval. The ledger stores a plain explanation.
**Rejected:** A read-only summary does not show rules, approval or money movement.

### 🏷️ Agent stack

**Q:** Which LLM provider does the agent use?
**A:** Anthropic API direct.
**Decision:** `llm_gateway` builds `ChatAnthropic` (from `langchain-anthropic`) with an API key from `BELO_LLM__ANTHROPIC_API_KEY`. The default model is `claude-sonnet-5-5`.
**Rejected:** Bedrock needs AWS accounts and model access for every developer.

**Q:** Which agent framework does the agent core use?
**A:** deepagents + LangGraph.
**Decision:** Port `build_payments_agent` and `stream_agent` from the reference. Keep `TodoListMiddleware`, `ToolCallLimitMiddleware`, `ModelCallLimitMiddleware` and the Postgres checkpointer.
**Rejected:** A different runtime makes the reference agent code non-reusable.

**Q:** Which backend do the guardrails use?
**A:** The OpenAI Decisions API with model `gpt-6-luna`.
**Decision:** `OpenAIDecisionsBackend` sends `predicate` questions (prompt injection, off-topic, coercion) to `client.decisions.create`. It blocks when a probability is at or above a configured threshold. A `PassThroughBackend` stays available for local development.
**Rejected:** Bedrock Guardrails need AWS. The Moderation API cannot judge custom policies such as "off-topic for banking".

**Q:** Does the skeleton include the memory module?
**A:** Stub facade only.
**Decision:** `modules/memory` exposes `recall` (returns `[]`) and `remember_decision_later` (no-op). The agent DB already has pgvector for the later port.
**Rejected:** The langmem port needs an embeddings provider. The reference used Bedrock Titan for this.

### 🏷️ Belo integration

**Q:** How does the agent reach Belo products in this stage?
**A:** Port + simulated adapter.
**Decision:** `modules/belo_gateway` defines a `BeloBackend` Protocol. The adapter in this stage is `SimulatedBeloBackend`, which stores seeded data in the product DB. A real Belo MCP/API adapter replaces it later with no changes to callers.
**Rejected:** A separate mock MCP server adds a process and a protocol before the flow works.

**Q:** Which Belo domain modules does the skeleton include?
**A:** accounts + payments, cards.
**Decision:** Create `accounts` (balances per currency), `payments` (operations, decisions, execution, approval) and `cards` (list, freeze, unfreeze). Yields and FX stay out of scope.
**Rejected:** Yields and FX are not needed for the hello-world flow.

**Q:** Which database layout?
**A:** Two DBs, like the reference.
**Decision:** The product DB (Postgres 17) holds the domain, ledger and runs. The agent DB (pgvector, Postgres 17) holds the LangGraph checkpoints and, later, the memory. `alembic.ini` has two sections, `[product]` and `[agent]`.
**Rejected:** One DB with two schemas diverges from the reference and makes the port harder.

### 🏷️ Platform conventions

**Q:** Which project name and settings prefix?
**A:** `belo-agent` / `BELO_`.
**Decision:** Every settings class uses `env_prefix="BELO_<AREA>__"`. Package names are `belo-agent`, `belo-agent-backend` and `belo-agent-frontend`.

**Q:** Does tooling enforce the layer rules?
**A:** Yes, with import-linter.
**Decision:** `backend/pyproject.toml` declares the import-linter contracts. `pnpm lint` runs `lint-imports`, so a violation fails the build.
**Rejected:** In the reference, documented-only rules broke in 6 modules.

**Q:** Where does the human approve `REVIEW` operations?
**A:** Web console + API.
**Decision:** Add `POST /operations/{id}/approve` and `POST /operations/{id}/reject`, plus an approvals page in the console.
**Rejected:** WhatsApp approval needs Kapso setup, so it is a later issue.

**Q:** How do run events reach the console?
**A:** SSE from FastAPI.
**Decision:** `modules/realtime` defines a `RealtimeBackend` Protocol with an in-process `InMemorySseBackend`. `GET /agent/runs/{id}/events` streams `text/event-stream`.
**Rejected:** AppSync needs AWS and a Lambda authorizer. Polling hides the step-by-step transparency.

### 🏷️ Tooling rule (added by the user after review)

**Q:** How do implementers create projects, dependencies and migrations?
**A:** Always with the native CLI of the tool. This is a mandatory rule.
**Decision:** Use `pnpm create next-app` for the frontend and `uv init` / `uv add` / `uv run` for Python. Use `alembic init` and `alembic revision --autogenerate` for the DB. Use `git init` and `pnpm init` / `pnpm add` for the workspace. Write a file by hand only when no CLI creates it. The full command table is in [01-proposal.md](01-proposal.md#rule-native-cli-first-mandatory).
**Rejected:** Copying generated files from the reference or writing them by hand. This gives stale versions, missing lockfile entries and boilerplate that drifts from the tool.

### 🏷️ Decisions taken by the agent (not asked)

- **Auth:** Port the JWT + bcrypt `auth` module and seed one demo user. The reason is that the reference pattern works.
- **Accountability module:** Do not create it. `payments` exposes the operation and decision lists. Add a read model when the ledger UI needs KPIs.
- **Money:** Use `Decimal` with `Numeric(20, 6)` and an ISO-like `Currency` StrEnum (`ARS`, `USD`, `USDC`, `BRL`, `MXN`, `COP`, `CLP`). The policy defines limits per currency, so FX is not needed yet.
- **Agent run limits:** The defaults are 120 s, 15 tool calls and 15 model calls. The hello-world needs fewer than 6 of each.
