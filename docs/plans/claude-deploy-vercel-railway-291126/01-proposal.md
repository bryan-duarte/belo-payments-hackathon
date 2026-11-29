# Deploy Kalendium on Vercel + Railway

**Request** (Bryan, 2026-11-29): find the cheapest way to deploy Kalendium. Bryan has Vercel Pro and no other hosting account. He picked **Vercel + Railway** from four options and asked for clear steps to set up the Postgres database.

## What runs where

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| V[Vercel: Next.js frontend]
  B -->|HTTPS + SSE, NEXT_PUBLIC_API_URL| API[Railway: backend container, 1 replica]
  API -->|private network| PG[(Railway: one Postgres 17 server\npgvector + pgaudit\nbelo_product / belo_agent / belo_audit)]
  API --> Belo[Belo MCP b2b.belo.app]
  Composio -->|POST /webhooks/mail| API
  Kapso -->|POST /webhooks/whatsapp| API
```

- **Frontend on Vercel Pro.** Next.js 16 fits as is. The browser calls the API directly, so the API's CORS list needs the Vercel domain.
- **Backend on Railway, one always-on container.** It cannot be a Vercel function: the FastAPI lifespan starts long-running loops (audit relay every 2s, webhook dispatcher every 2s, calendar dispatcher every 30s, daily advisor on APScheduler), listens on Postgres LISTEN/NOTIFY, keeps SSE runs open up to 120s and parses PDFs in child processes. Keep **one replica**, so the loops run once.
- **One Postgres server on Railway** holds the three databases. The backend's bootstrap already creates them and the audit login role. The image is `pgvector/pgvector:pg17` plus the pgaudit package, with `pgaudit` preloaded, so the audit statement log is on, as it is locally.

## Cost

Railway Hobby is $5/month with $5 of usage included; RAM $10/GB/month, CPU $20/vCPU/month, volume $0.15/GB/month. Expected: backend ~0.5-1 GB idle, Postgres ~0.3 GB, low CPU, so **~$10-15/month**. Vercel is already paid. LLM costs are separate.

## Main risk: Belo's Cloudflare

Cloudflare returned 403 for `b2b.belo.app` from cloud sandboxes. Railway also runs on datacenter IPs. The first step after the first deploy is `scripts.check_belo_reachability` inside the Railway container. If it reports blocked, the fallback for the demo is the backend on Bryan's Mac behind a tunnel, while the frontend stays on Vercel.

## Out of scope

Creating accounts, deploying, and changing app behavior. Bryan creates the Railway project and the Vercel project with the guide.
