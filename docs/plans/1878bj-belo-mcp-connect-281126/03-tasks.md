# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Use the native CLI for dependencies and migrations: `uv add`, `uv run alembic -n product revision --autogenerate`, `pnpm --filter belo-agent-frontend add`.

### [Spike and dependencies](04-implementation/01-spike-and-deps/spec.md)
- [x] Add `langchain[mcp]` and `cryptography` with `uv add`
- [ ] Write `scripts/belo_probe.py` (metadata + DCR + login + `list_tools` dump)
- [ ] Run the probe on Bryan's machine and save `docs/.../belo-tools.json`
- [ ] **Commit.** `chore(belo): add mcp deps and belo probe script` ← after steps 1-3

### [Belo connection](04-implementation/02-belo-connection/spec.md)
- [x] Add `BeloSettings` (url, public API url, console url, token key)
- [x] Add the 3 tables and the migration
- [x] Write `oauth.py` (discovery, DCR, PKCE, exchange, refresh)
- [x] Write the encrypted `connections.py` repository
- [x] **Commit.** `feat(belo-gateway): store per-user belo oauth connections` ← after steps 1-4
- [x] Add the `belo` router (status, connect, callback, disconnect)
- [x] **Commit.** `feat(api): add belo connect and oauth callback endpoints` ← after step 5

### [MCP tools](04-implementation/03-mcp-tools/spec.md)
- [ ] Write `BeloTokenAuth(httpx.Auth)`
- [ ] Write `open_belo_session(owner_id)` with `MCPAdapter`
- [ ] Classify tools (read / money / unknown)
- [ ] Wrap money tools behind `PaymentsClient.request_payment`
- [ ] Add `AWAITING_BELO` status and the `belo_approval` run event
- [ ] Refuse a run without a connection
- [ ] **Commit.** `feat(agent): load per-user belo mcp tools behind the rules engine` ← after steps 1-6

### [Retire the simulated bank](04-implementation/04-retire-simulated-bank/spec.md)
- [ ] Point `accounts` at the Belo balance tool
- [ ] Delete `SimulatedBeloBackend`, seeds, cards module and router
- [ ] Drop the simulated tables in the same migration chain
- [ ] Replace bank tests with an in-memory FastMCP fake
- [ ] **Commit.** `refactor(belo-gateway): replace simulated bank with belo mcp` ← after steps 1-4

### [Console connect](04-implementation/05-console-connect/spec.md)
- [ ] Add the "Belo account" page and nav entry
- [ ] Add `BeloApprovalCard` with a 15-minute countdown
- [ ] Show a "Connect Belo first" banner on runs
- [ ] **Commit.** `feat(console): connect belo account and show belo approvals` ← after steps 1-3

### Quality gate
- [ ] `pnpm check` (Biome, ruff, import-linter) and `uv run pytest`
- [ ] Live run on Bryan's machine: connect, "what's my balance", a small transfer to a test belotag, confirm with the email code
- [ ] Rebase the migration `down_revision` onto the latest `main` head before merge

```mermaid
flowchart LR
  M1[01 Spike + deps] --> M2[02 Connection]
  M2 --> M3[03 MCP tools]
  M3 --> M4[04 Retire simulated]
  M2 --> M5[05 Console]
  M3 --> M5
  M4 --> QG[Quality gate]
  M5 --> QG
```

## Implementation notes (2026-11-28)

Module 2 built on branch `claude/project-thread-m2stg4`. Module 1 step 1 (deps) was done with it. The probe (steps 2-3) still waits for Bryan's machine.

Deviations from the plan, and why:
- **Separate `BeloConnectionService` and `BeloConnectionClient`.** The simulated bank stays in `BeloGatewayService` until module 4, so the connection flow has its own facade inside `modules/belo_gateway`. Module 4 can merge them.
- **No FK from `belo_connections.owner_id` to `users`.** Other per-owner tables have none, and tests use random owners.
- **`can_operate` is `null` until we know Belo's scope names.** `BELO_BELO__OPERATE_SCOPES` lists which granted scopes mean "Operar". Fill it in after the probe.
- **The pending state row keeps the `client_id` it was started with.** A re-registration in between then fails cleanly with `expired_state`, not with a confusing token error.
- **Discovery is cached in memory per process.** It is retried on the next connect if it failed.

Verified: 12 new tests against a fake Belo OAuth server on `httpx.MockTransport`. They cover PKCE, single DCR, encrypted storage, replay, TTL, denial, issuer mismatch, a rejected exchange, revoke on disconnect, refresh without rotation and the callback redirect. The full suite passes (57), and ruff and import-linter are clean. Smoke check: the app boots, `GET /belo/connection` without a token returns 401, and a bad callback returns 302 to `/belo?status=error&reason=expired_state`. **Not verified live:** Cloudflare blocks Belo from the cloud sandbox.
