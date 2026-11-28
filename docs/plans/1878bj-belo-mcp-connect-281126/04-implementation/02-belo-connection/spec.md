# Belo connection

| | |
|---|---|
| **What changes** | A user can connect and disconnect their Belo account. The backend stores their tokens encrypted. |
| **Who notices** | The console user (module 05) and the agent runner (module 03). |
| **Files** | ~7 new · 5 edited · 0 deleted |
| **Depends on** | [Spike and dependencies](../01-spike-and-deps/spec.md) |

## Today → Proposed

**Today.** No user has a Belo identity in our system.

**Proposed.** `POST /belo/connect` returns Belo's authorize URL. After login, Belo calls `GET /belo/oauth/callback`. The backend exchanges the code and redirects to `/belo?status=connected`. `GET /belo/connection` reports `connected`, `needs_reconnect` or `disconnected`, plus `can_operate`.

## Files

| File | Change | What happens |
|---|---|---|
| `backend/core/config.py` | `EDIT` | `BeloSettings` (area `BELO`): `mcp_url`, `api_public_url`, `console_url`, `token_key: SecretStr`, `client_name`. |
| `backend/modules/belo_gateway/models.py` | `REWRITE` | `belo_oauth_clients`, `belo_connections`, `belo_oauth_states`. |
| `backend/modules/belo_gateway/oauth.py` | `NEW` | Discovery, DCR, PKCE, code exchange, refresh. |
| `backend/modules/belo_gateway/connections.py` | `NEW` | Repository with Fernet encrypt/decrypt. |
| `backend/modules/belo_gateway/service.py` | `REWRITE` | `start_connect`, `finish_connect`, `status`, `disconnect`. |
| `backend/contracts/belo.py` | `REWRITE` | `BeloConnectionStatus`, `BeloConnectStart`, `BeloConnectionState`. |
| `backend/clients/belo_gateway.py` | `REWRITE` | Thin client over the new facade. |
| `backend/api/routers/belo.py` | `NEW` | 4 endpoints. The callback is public; the others use `CurrentUserDep`. |
| `.env.example` | `EDIT` | `BELO_BELO__*` keys, with how to make a Fernet key. |

## Data

| Table | Columns | Notes |
|---|---|---|
| `belo_oauth_clients` | `issuer` PK, `client_id`, `client_secret_enc` null, `redirect_uri`, `registered_at` | One DCR per deployment and redirect URI, not per user. Register again if the redirect URI changes or Belo answers `invalid_client`. |
| `belo_connections` | `owner_id` PK FK users, `access_token_enc`, `refresh_token_enc`, `expires_at` timestamptz, `scope`, `status`, `connected_at`, `updated_at` | `status` ∈ `connected`, `needs_reconnect`. A disconnect deletes the row. |
| `belo_oauth_states` | `state` PK, `owner_id`, `code_verifier_enc`, `created_at` | Single use, 10-minute TTL. Delete on callback and sweep old rows at startup. |

Migration: `uv run alembic -n product revision --autogenerate -m "add belo connections"`. Rebase `down_revision` onto the latest head before merge, because the other threads add migrations too.

## Endpoints

| Method | Path | Auth | Returns |
|---|---|---|---|
| `GET` | `/belo/connection` | JWT | `{status, can_operate, connected_at}` |
| `POST` | `/belo/connect` | JWT | `{authorize_url}` |
| `GET` | `/belo/oauth/callback?code&state` (or `?error`) | none: the `state` row identifies the owner | `302 {console_url}/belo?status=connected\|error&reason=…` |
| `DELETE` | `/belo/connection` | JWT | `204`. Calls Belo's revocation endpoint if it has one. Otherwise Belo's access still lasts up to 15 min, and the page says so. |

## Steps

- [ ] **1. Settings.** Fail at startup if `token_key` is not a valid Fernet key.
- [ ] **2. Tables + migration.** See Data.
    - *Done when* `upgrade head` and `downgrade -1` both pass.
- [ ] **3. `oauth.py`.** Use `mcp.client.auth.utils` for `build_protected_resource_metadata_discovery_urls` and `build_oauth_authorization_server_metadata_discovery_urls`, then parse them with `OAuthMetadata` / `ProtectedResourceMetadata`. DCR with `token_endpoint_auth_method="none"`, grant types `authorization_code` + `refresh_token`, and `redirect_uris=[{api_public_url}/belo/oauth/callback]`. Send `resource=<mcp_url>` (RFC 8707) on the authorize and token requests. Request every scope in `scopes_supported`, because the user un-ticks what they don't want on Belo's screen.
    - *Done when* tests against an `httpx.MockTransport` cover discovery, registration, exchange and refresh.
- [ ] **4. Encrypted repository.** `save_tokens`, `load_tokens`, `mark_needs_reconnect`, `delete`. Read the granted scopes from the token response, not from the request.
    - *Done when* a raw `SELECT` shows only ciphertext.
- [ ] **5. Router.** Validate `state` (exists, younger than 10 min, single use) before the exchange.
    - *Done when* a replayed callback returns `error&reason=expired_state`.

## Changes

```callstack [POST /belo/connect → callback]
 belo_router.connect(user)
 └── BeloGatewayService.start_connect(owner_id)
     ├── oauth.discover(mcp_url)              # cached in memory per process
     ├── oauth.ensure_client(meta, redirect)  # belo_oauth_clients, DCR only once
     ├── verifier, challenge = pkce()         # S256
     └── states.insert(state, owner_id, enc(verifier))
 → {authorize_url}

 belo_router.callback(code, state)
 └── BeloGatewayService.finish_connect(code, state)
     ├── states.pop(state)                    # 10 min TTL, single use
     ├── oauth.exchange(code, verifier, resource=mcp_url)
     └── connections.save(owner_id, tokens, scope)
 → 302 /belo?status=connected
```

> [!WARNING]
> The callback has no JWT. Never take `owner_id` from the query string. It comes only from the `state` row.
