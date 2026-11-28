# Monorepo bootstrap

| | |
|---|---|
| **What changes** | The empty folder becomes a git repo with a pnpm + turbo workspace and two local Postgres services. |
| **Who notices** | Developers. |
| **Files** | 6 new · 0 edited · 0 deleted |
| **Depends on** | Nothing |

## Today → Proposed

**Today.** `belo-payments-hackathon` is an empty folder and not a git repo. Nothing runs.

**Proposed.** `git status` works on branch `1878bj/cer-60-basic`. `pnpm dev`, `pnpm build` and `pnpm lint` run through turbo. `docker compose up -d` starts the product DB and the agent DB.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `package.json` | `NEW` | `+13` | Created by `pnpm init`. Turbo added by `pnpm add -Dw turbo`. Scripts edited by hand. |
| `pnpm-workspace.yaml` | `NEW` | `~+3` | Lists `backend` and `frontend`. |
| `turbo.json` | `NEW` | `~+16` | Tasks `build`, `lint`, `dev` (persistent, no cache). |
| `docker-compose.yml` | `NEW` | `+26` | `postgres-product` (pg17, port 5432) and `postgres-agent` (pgvector pg17, port 5434). |
| `.gitignore` | `NEW` | `~+20` | Python, Node, `.env`, `.turbo`, `.next`, `.venv`. |
| `.env.example` | `NEW` | `~+20` | Every `BELO_*` variable with a safe dummy value. |

## Steps

> [!WARNING]
> Follow the native CLI rule of [the proposal](../../01-proposal.md#rule-native-cli-first-mandatory). Create projects, dependencies and migrations with their CLI, never by hand.


### Unit 1 — `chore(repo): initialize pnpm turbo workspace`

- [ ] **1. Initialize git.** Run `git init -b 1878bj/cer-60-basic` in the repo root. Do not add a remote.
    - *Done when* `git rev-parse --abbrev-ref HEAD` prints `1878bj/cer-60-basic`.
- [ ] **2. Create the workspace with pnpm.** Run `pnpm init` and `pnpm add -Dw turbo`. Set the name to `belo-agent` and add the turbo scripts. Write `pnpm-workspace.yaml` and `turbo.json` by hand, because no CLI creates them.
    - *Done when* `pnpm install` finishes with no error and `pnpm-lock.yaml` exists.
- [ ] **3. Create `.gitignore` and `.env.example`.** List every variable from the `Settings` contract in [Backend foundation](../02-backend-foundation/spec.md#contracts).
    - *Done when* `git status` does not show `.env`, `node_modules` or `.venv`.

### Unit 2 — `build(compose): add product and agent postgres services`

- [ ] **4. Add `docker-compose.yml`.** Define the two Postgres services with named volumes and health checks. Do not add a `backend` service yet.
    - *Done when* `docker compose up -d` shows both services as `healthy`.

> [!WARNING]
> Use the image `pgvector/pgvector:pg17` for the agent DB. The checkpointer and the later memory port need the `vector` extension.

## Changes

> [!NOTE]
> Snippets are orientative.

### `package.json`

```diff
--- /dev/null
+++ b/package.json
@@ -0,0 +1,13 @@
+{
+  "name": "belo-agent",
+  "private": true,
+  "packageManager": "pnpm@10.30.3",
+  "scripts": {
+    "dev": "turbo run dev",
+    "build": "turbo run build",
+    "lint": "turbo run lint"
+  },
+  "devDependencies": {
+    "turbo": "^2.5.0"
+  }
+}
```

### `docker-compose.yml`

```diff
--- /dev/null
+++ b/docker-compose.yml
@@ -0,0 +1,26 @@
+services:
+  postgres-product:
+    image: postgres:17
+    environment:
+      POSTGRES_USER: belo
+      POSTGRES_PASSWORD: belo
+      POSTGRES_DB: belo_product
+    ports: ["5432:5432"]
+    volumes: [product-data:/var/lib/postgresql/data]
+    healthcheck:
+      test: ["CMD-SHELL", "pg_isready -U belo"]
+      interval: 5s
+  postgres-agent:
+    image: pgvector/pgvector:pg17
+    environment:
+      POSTGRES_USER: belo
+      POSTGRES_PASSWORD: belo
+      POSTGRES_DB: belo_agent
+    ports: ["5434:5432"]
+    volumes: [agent-data:/var/lib/postgresql/data]
+    healthcheck:
+      test: ["CMD-SHELL", "pg_isready -U belo"]
+      interval: 5s
+volumes:
+  product-data:
+  agent-data:
```

> [!DECISION]
> Use port 5434 for the agent DB, like the reference. Developers who run both repos then get no port conflicts with existing habits.
