# Belo Agent: Connect Real Belo Accounts Through MCP

> "Your agent can see your money now. It still can't spend it without asking twice."

## Overview

**Request**: Give the deep agent the real Belo MCP server (`https://b2b.belo.app/mcp`). Each user connects their own Belo account from the console. The real Belo account **replaces the simulated bank completely**.

**Created**: 2026-11-28

**Linear**: none yet · branch `claude/project-thread-m2stg4`

## What

1. **Connect.** A console page "Belo account" has a **Connect Belo** button. The user logs in on Belo (Google or email code) and picks the permissions: *Consultar* (read) and optionally *Operar* (transfer, convert, pix). Belo sends the user back to the console, now connected.
2. **Per-user tools.** Every agent run opens an MCP session to Belo with **that user's** token, loads Belo's tools and hands them to `create_deep_agent`.
3. **Money still goes through our rules.** The LLM never gets a raw Belo tool that moves money. Each such tool is wrapped. Our policy engine decides `EXECUTE`, `REVIEW` or `BLOCK` first. Only then does the wrapper call Belo.
4. **Belo approval link.** Belo answers a money tool with an approval link that expires in 15 minutes. The user opens it, sees the amount and fee, and confirms with an email code. The console shows that link as a card with a countdown.
5. **No simulated bank.** `SimulatedBeloBackend`, its seed scripts and the cards module are removed. Without a Belo connection, the agent does not start a run. It returns "Connect your Belo account first".

## Why

The hackathon judges Belo integrations. A simulated bank proves the rules engine, but not the product. Belo's own approval step (link + email code) adds a second human check after our rules. That is a strong "human control" story: our rules decide, then Belo asks the user.

## How deepagents does MCP (research)

- deepagents has **no MCP config of its own**. MCP tools are normal LangChain tools passed to `create_deep_agent(tools=...)`.
- The loader is `langchain.mcp.MCPAdapter` (beta, in `langchain[mcp]>=1.4`, built on FastMCP 4). `MultiServerMCPClient` from `langchain-mcp-adapters` is now this one class.
- Auth goes on a `fastmcp.Client(url, auth=...)`. `auth` takes a bearer string, `"oauth"` or any `httpx.Auth`.
- `auth="oauth"` / `fastmcp.client.auth.OAuth` **does not fit a web backend**. It opens a browser and starts a callback server on `localhost` inside one coroutine. Our flow spans two HTTP requests (start → callback), for many users.
- The documented multi-tenant pattern is to build a `Client` per run with that user's credentials. Our agent is already built per run (`runner._run_agent`), so this fits.
- By default each tool call opens and closes its own session. Keeping `async with MCPAdapter(...)` open for the whole run reuses one connection.
- MCP elicitation (including URL mode) shows up as a LangGraph `interrupt`. Belo might use this for approvals instead of returning a link in the tool result. The spike (module 01) answers this.

Sources: [deepagents tools](https://docs.langchain.com/oss/python/deepagents/tools), [LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp), [MCP auth](https://docs.langchain.com/oss/python/langchain/mcp/auth), [MCP in LangChain blog](https://www.langchain.com/blog/mcp-in-langchain-stateless-protocol-elicitation-and-more).

## Impact

- Product DB: 3 new tables (`belo_oauth_clients`, `belo_connections`, `belo_oauth_states`). The simulated bank tables are dropped. This needs one migration of our own. Rebase its `down_revision` onto the latest head before merging.
- New dependencies: `langchain[mcp]` (FastMCP 4.2, `mcp` 2.3) and `cryptography` (Fernet).
- Removed: the `cards` module, `cards` router, `SimulatedBeloBackend`, `seed_demo_bank.py` and `demo_history.py`.
- The plan has 5 modules: spike + deps, Belo connection, MCP tools, retire the simulated bank, console connect.

## Flow

```mermaid
sequenceDiagram
  participant U as User (console)
  participant API as Backend
  participant B as Belo OAuth + MCP
  U->>API: POST /belo/connect (JWT)
  API->>B: discover metadata, register client once (DCR)
  API-->>U: {authorize_url}  (state + PKCE stored)
  U->>B: login + choose permissions
  B->>API: GET /belo/oauth/callback?code&state
  API->>B: exchange code (PKCE) → access + refresh
  API-->>U: 302 /belo?status=connected
  U->>API: POST /agent/runs "Transfer 5 USDT to @ana"
  API->>B: MCP session with user's token, list tools
  Note over API: wrapped money tool → policy.decide
  API->>B: call transfer tool (EXECUTE only)
  B-->>API: approval link (15 min)
  API-->>U: SSE belo_approval card + countdown
  U->>B: open link, confirm with email code
```

## Layer map

```text
backend/
├── modules/belo_gateway/   REWRITTEN: MCP gateway, not a simulated bank
│   ├── oauth.py            discovery, DCR, PKCE, code exchange, refresh
│   ├── token_auth.py       BeloTokenAuth(httpx.Auth): bearer + refresh-before-expiry
│   ├── connections.py      encrypted token store (repository)
│   ├── session.py          open_belo_session(owner_id) → MCPAdapter + tools
│   └── service.py          BeloGatewayService facade (connect, callback, status, disconnect, session)
├── modules/agent/tools.py  wraps Belo money tools behind policy; passes read tools through
├── api/routers/belo.py     NEW: /belo/connection, /belo/connect, /belo/oauth/callback
└── contracts/belo.py       REWRITTEN: BeloConnectionStatus, BeloApproval, BeloToolKind
frontend/src/app/(console)/belo/page.tsx   NEW: connect / status / disconnect
frontend/src/components/runs/BeloApprovalCard.tsx   NEW: link + countdown
```

## Rule: native CLI first (mandatory)

Same rule as [CER-60](../1878bj-cer-60-basic-monorepo-base-271126-X/01-proposal.md#rule-native-cli-first-mandatory): `uv add`, `uv run alembic -n product revision --autogenerate`, `pnpm --filter belo-agent-frontend add`.

## Watch out

> [!WARNING]
> Cloudflare blocks `b2b.belo.app` from the cloud sandbox and from the in-app browser pane (HTTP 403). Run the spike and every live test **on Bryan's machine**. Unit tests use an in-memory FastMCP server and never touch Belo.

> [!WARNING]
> Never give the LLM a raw Belo tool that moves money. Classify every tool. Treat an unknown tool as a money tool until it is classified, and keep it out of the LLM's list.

> [!WARNING]
> Never log or emit tokens, the code verifier or the full authorize URL. Tokens are Fernet-encrypted at rest. The key is `BELO_BELO__TOKEN_KEY` and is never stored in the DB.

> [!WARNING]
> The `foundation` branch (domain event bus) seeds 60 days of history into the simulated bank. Module 04 deletes that seed. Merge module 04 **after** the foundation branch, and move its history demo onto the Belo `movements` tool.

## Open questions (answered by the spike)

1. Exact Belo tool names, input schemas and MCP annotations (`readOnlyHint`, `destructiveHint`).
2. Does a money tool **return** the approval link, or ask through **URL elicitation**? And how does "the agent finds out on its own" work: a status tool, a blocking call, or a notification?
3. The scopes Belo advertises (`scopes_supported`), and whether it has a revocation endpoint.
4. Whether Belo accepts our `redirect_uri` on `http://localhost:8000` in development.
