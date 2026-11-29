# Preferences

| Question | Bryan's choice | Date |
|---|---|---|
| Where to deploy | Vercel (frontend) + Railway (backend + Postgres) | 2026-11-29 |
| Postgres guidance | Wanted: image, the three databases, migrations, env vars, backups | 2026-11-29 |

## Defaults taken (small, reversible)

- One Postgres server for the three databases, not three services: it's cheaper and the backend bootstrap already creates them.
- Keep pgaudit (same image as local dev, plus pgvector) rather than drop it.
- Migrations keep running at container start (`docker-entrypoint.sh`), as today.
- Backups: Railway volume backups when the plan offers them, plus a `pg_dump` script Bryan can run from his Mac.
