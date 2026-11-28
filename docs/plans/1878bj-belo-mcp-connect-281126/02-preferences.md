# User Preferences & Decisions

## 💬 Q&A and Rationale

### 🏷️ Scope

**Q:** Should real Belo MCP replace the simulated bank or sit beside it?
**A:** Replace it entirely. *(Bryan, 2026-11-28)*
**Decision:** Remove `SimulatedBeloBackend`, its seed and the cards module. A user must connect Belo before the agent runs. Tests use an in-memory fake MCP server.
**Rejected:** "Beside it" keeps two code paths for every tool. "Reads only" never shows real money movement.

### 🏷️ OAuth

**Q:** Who runs the OAuth flow?
**A:** Our backend, in two HTTP legs. *(default, open to change)*
**Decision:** `POST /belo/connect` does discovery, dynamic client registration (once per deployment) and PKCE. It returns `authorize_url`. `GET /belo/oauth/callback` exchanges the code. We use `mcp.client.auth.utils` for the discovery URLs and metadata parsing.
**Rejected:** `fastmcp.client.auth.OAuth` / `auth="oauth"` opens a browser and a `localhost` callback server inside one coroutine. It is built for desktop clients, not for many users of one web server.

**Q:** How does the runtime refresh tokens?
**A:** A small `BeloTokenAuth(httpx.Auth)`. *(default)*
**Decision:** It sends the stored bearer, refreshes 60 s before expiry under a per-owner lock and saves the new pair. A failed refresh or a 401 marks the connection `NEEDS_RECONNECT`, and the agent tells the user to reconnect.
**Rejected:** `mcp`'s `OAuthClientProvider` with a DB `TokenStorage` also refreshes. But on a refresh failure it falls into the interactive flow and needs redirect/callback handlers, which a background run cannot serve.

### 🏷️ Storage

**Q:** Where do the tokens live?
**A:** Product Postgres, Fernet-encrypted. *(default)*
**Decision:** `belo_connections` holds the access token, refresh token and expiry per owner, plus the granted scope. The key comes from `BELO_BELO__TOKEN_KEY`.
**Rejected:** Plain-text columns leak with any DB dump. Keeping tokens only in memory loses every connection on restart.

### 🏷️ Connect UX

**Q:** How does the connect flow look?
**A:** A "Belo account" page, with a same-tab redirect. *(default)*
**Decision:** The console sends its JWT with `fetch` (no cookies), so it first calls `POST /belo/connect` and then sets `window.location` to the returned URL. Belo returns to the backend callback, which redirects to `/belo?status=connected|error`. The page shows the status, the granted permissions (read / operate) and a Disconnect button.
**Rejected:** A popup with `postMessage` adds popup-blocker and cross-window problems for little gain.

### 🏷️ Control

**Q:** Do our rules still run when Belo already asks for approval?
**A:** Yes. *(default)*
**Decision:** Every money tool is wrapped. `PaymentsClient.request_payment` runs first. `BLOCK` never reaches Belo. `REVIEW` waits for console approval and then calls Belo. `EXECUTE` calls Belo right away. Belo's link and email code are a second check, not a replacement.
**Rejected:** Passing Belo's tools straight to the LLM drops the "clear rules" must-have and the decision ledger.
