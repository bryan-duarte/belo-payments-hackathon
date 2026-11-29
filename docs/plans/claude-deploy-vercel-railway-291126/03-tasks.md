# Tasks

- [x] Plan (this folder)
- [x] `infra/postgres/`: one Postgres 17 image with pgvector + pgaudit, `PGDATA` in a subfolder of the volume, `railway.json`
- [x] `backend/railway.json`: Dockerfile build, `/health` check, 1 replica; entrypoint listens on `$PORT`
- [x] `scripts.check_belo_reachability` + tests
- [x] `infra/postgres/backup.sh` (pg_dump of the three databases); `backups/` git-ignored
- [x] `docs/DEPLOY.md`: Postgres, backend, Belo check, Vercel, webhooks, backups
- [x] Verify

## Implementation notes

Verified in the cloud sandbox:
- `backend/docker-entrypoint.sh`, run unchanged, against one `pgvector/pgvector:pg17` server with `PGDATA=/var/lib/postgresql/data/pgdata` and `PORT=8123`. Bootstrap created `belo_product`, `belo_agent` and `belo_audit`, all migrations ran, `vector` is installed in `belo_agent`, the log shows `backend_started`, and `/health` returned ok on port 8123.
- 4 new tests pass. `ruff check`, `ruff format --check` and `lint-imports` are clean.

Not verified here:
- The pgaudit `apt-get` step of `infra/postgres/Dockerfile`. The sandbox's network policy blocks the Debian/PGDG mirrors. It's the same package line as `infra/postgres-audit/Dockerfile`, on the same Debian + PGDG base. It will run on Railway's builder.
- Railway and Vercel themselves, and Belo reachability from Railway (step 3 of `docs/DEPLOY.md`).
