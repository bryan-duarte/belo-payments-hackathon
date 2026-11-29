# Deploy Kalendium: Vercel + Railway

The frontend runs on Vercel. The backend and one Postgres server run on Railway. Expect about **$10-15/month on Railway** (Hobby: $5 that includes $5 of usage; RAM $10/GB/month, CPU $20/vCPU/month, volume $0.15/GB/month). Vercel Pro is already paid, and LLM costs are separate.

```
Browser ──> Vercel (Next.js)                         Composio ──┐
   └──────> Railway backend  (FastAPI, 1 replica) <─────────────┤ webhooks
                 │ private network                   Kapso ─────┘
                 └──> Railway postgres (pgvector + pgaudit)
                        belo_product · belo_agent · belo_audit
```

Why the backend is not on Vercel: it is one long-running process. At startup it starts loops (audit relay, webhook dispatcher, calendar dispatcher, daily advisor), listens on Postgres LISTEN/NOTIFY and streams SSE runs. Vercel functions stop between requests. Keep the backend at **one replica** so each loop runs once.

Order: 1. Postgres, 2. backend, 3. check Belo, 4. Vercel, 5. point webhooks, 6. backups.

---

## 1. Postgres on Railway

One Postgres 17 server holds all three databases. The image is `infra/postgres/Dockerfile`: `pgvector/pgvector:pg17` plus pgaudit, with pgaudit preloaded. You don't create the databases or the audit role by hand. The backend's startup (`core.db.bootstrap`) creates `belo_product`, `belo_agent` and `belo_audit`, and the `belo_audit_app` login role. Then the migrations run.

1. On railway.com, create a project and choose **Deploy from GitHub repo**, then pick `bryan-duarte/belo-payments-hackathon`. Rename the service to **`postgres`**. The name matters, because it becomes the private hostname `postgres.railway.internal`.
2. In the service's **Settings**:
   - **Root Directory**: `/infra/postgres`
   - **Config-as-code file path**: `/infra/postgres/railway.json`
   - **Networking**: don't generate a public domain. The backend reaches it privately.
3. Right-click the service and choose **Attach Volume**, with mount path **`/var/lib/postgresql/data`**. Without a volume, every redeploy wipes the data. The image keeps the cluster in `pgdata/` inside the mount, because a fresh volume has a `lost+found` folder that `initdb` refuses.
4. **Variables**:

   | Variable | Value |
   |---|---|
   | `POSTGRES_USER` | `belo` |
   | `POSTGRES_PASSWORD` | a long random string (`openssl rand -hex 24`) |
   | `POSTGRES_DB` | `postgres` |

5. Deploy. The log should end with `database system is ready to accept connections`.

**Check it (optional).** Open a shell with `railway ssh --service postgres` and run `psql -U belo -d postgres -c "show shared_preload_libraries"`. It should print `pgaudit`. After the backend's first start, `\l` lists the three `belo_*` databases.

## 2. Backend on Railway

1. In the same project, choose **New**, then **GitHub Repo** and the same repo. Rename the service to **`backend`**.
2. **Settings**:
   - **Root Directory**: `/backend`
   - **Config-as-code file path**: `/backend/railway.json`. It builds `backend/Dockerfile`, health-checks `/health`, runs 1 replica and restarts on failure.
   - **Networking**: click **Generate Domain**. You get `https://backend-xxxx.up.railway.app`. That's your **API URL**. The container listens on Railway's `$PORT`.
3. **Variables**. Use the **Raw Editor**, paste `.env.example`, then change these lines (`${{postgres.POSTGRES_PASSWORD}}` is a Railway reference, so leave it written exactly like that):

   ```env
   BELO_DB__PRODUCT_URL=postgresql://belo:${{postgres.POSTGRES_PASSWORD}}@postgres.railway.internal:5432/belo_product
   BELO_DB__AGENT_URL=postgresql://belo:${{postgres.POSTGRES_PASSWORD}}@postgres.railway.internal:5432/belo_agent
   BELO_DB__AUDIT_ADMIN_URL=postgresql://belo:${{postgres.POSTGRES_PASSWORD}}@postgres.railway.internal:5432/belo_audit
   # Pick a new password: bootstrap creates this role with it.
   BELO_DB__AUDIT_URL=postgresql://belo_audit_app:<new-random-password>@postgres.railway.internal:5432/belo_audit
   BELO_DB__POOL_SIZE=5
   BELO_DB__MAX_OVERFLOW=5

   BELO_JWT__SECRET=<openssl rand -hex 32>
   # New Fernet key; never reuse the one in .env.example.
   BELO_BELO__TOKEN_KEY=<python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())">
   BELO_BELO__API_PUBLIC_URL=https://backend-xxxx.up.railway.app
   BELO_BELO__CONSOLE_URL=https://<your-app>.vercel.app
   BELO_COMPOSIO__CALLBACK_URL=https://<your-app>.vercel.app/onboarding/gmail/callback
   BELO_CORS__ORIGINS=["https://<your-app>.vercel.app"]
   BELO_APP__LOG_FORMAT=json
   ```

   Also fill in the real keys (Anthropic, OpenAI, Composio, Kapso, Tavily), as in your local `.env`. Remove the three `BELO_*_DB_PORT` lines, because they're only for docker compose.
4. Deploy. Every start runs `core.db.bootstrap`, then `alembic upgrade head` for product, agent and audit, then uvicorn. A migration error stops the deploy, and the previous version keeps serving. Look for `backend_started` in the logs, and check that `https://backend-xxxx.up.railway.app/health` returns `{"status":"ok"}`.
5. Demo user: run `railway ssh --service backend`, then `uv run --no-sync python -m scripts.seed_demo_user`.

You'll know the Vercel URL only after step 4. You can deploy the backend first and update `CONSOLE_URL`, `CALLBACK_URL` and `CORS__ORIGINS` afterwards. Railway redeploys when variables change.

## 3. Check that Belo answers from Railway (do this before the demo)

Cloudflare has blocked Belo's MCP from cloud machines before. Run this inside the backend:

```sh
railway ssh --service backend
uv run --no-sync python -m scripts.check_belo_reachability
```

- `reachable: Belo asked for OAuth (401)` means you're good.
- `blocked: Cloudflare refused this IP (403)` means Railway can't reach Belo. The fallback for the demo is to run the backend on your Mac behind a tunnel with a fixed domain (Cloudflare Tunnel or ngrok). The frontend stays on Vercel, with `NEXT_PUBLIC_API_URL` pointing at the tunnel.

## 4. Frontend on Vercel

1. **Add New, then Project**, and import the same repo.
2. **Root Directory**: `frontend`. The framework (Next.js) is detected.
3. **Environment variables** (Production). `NEXT_PUBLIC_*` values are baked in at build time, so redeploy after you change them:

   | Variable | Value |
   |---|---|
   | `NEXT_PUBLIC_API_URL` | `https://backend-xxxx.up.railway.app` |
   | `NEXT_PUBLIC_SITE_URL` | `https://<your-app>.vercel.app` (or your custom domain) |
   | `ENABLE_EXPERIMENTAL_COREPACK` | `1`, so Vercel uses the pinned `pnpm@12.23.0` |

4. Deploy. Then put the final Vercel URL into the backend variables from step 2.3.

## 5. Point the webhooks at the API

| Service | Where | URL |
|---|---|---|
| Composio (Gmail trigger) | trigger / webhook settings | `https://backend-xxxx.up.railway.app/webhooks/mail` |
| Kapso (WhatsApp sandbox) | webhook settings | `https://backend-xxxx.up.railway.app/webhooks/whatsapp` |

Keep the same webhook secrets as the backend variables. Belo's OAuth callback (`/belo/oauth/callback`) comes from `BELO_BELO__API_PUBLIC_URL` and registers itself, so there's nothing to set in Belo.

## 6. Backups and database access

- **Railway volume backups.** If the `postgres` volume shows a **Backups** tab on your plan, turn on daily backups.
- **Manual dumps from your Mac.** In the `postgres` service, under Settings and Networking, enable a **TCP Proxy** on port 5432. Then run:

  ```sh
  PG_ADMIN_URL='postgresql://belo:<POSTGRES_PASSWORD>@<proxy-host>:<proxy-port>' infra/postgres/backup.sh
  ```

  It writes `backups/<timestamp>/belo_{product,agent,audit}.dump` (git-ignored). The script prints how to restore with `pg_restore`. The proxy exposes the DB to the internet, so turn it off when you're done.
- **psql / a GUI.** Use the same TCP proxy URL with `/belo_product`, `/belo_agent` or `/belo_audit` appended. `railway connect postgres` also works.

## Costs and limits

- In Railway, under **Workspace settings, Usage**, set a **usage limit** (for example $20) so a bug can't run up the bill.
- Railway briefly runs the old and new backend together during a redeploy. The calendar dispatcher claims items with a lease, so a short overlap is safe.
- Scaling the backend to more replicas would run every background loop once per replica. Split the loops into a worker service before you do that.
