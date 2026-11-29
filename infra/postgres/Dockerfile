# One Postgres 17 server for production (Railway): pgvector for the agent DB and pgaudit
# for the audit DB. The backend bootstrap creates belo_product, belo_agent and belo_audit.
FROM pgvector/pgvector:pg17

RUN apt-get update \
    && apt-get install -y --no-install-recommends "postgresql-${PG_MAJOR}-pgaudit" \
    && rm -rf /var/lib/apt/lists/*

# Railway mounts the volume at /var/lib/postgresql/data, and a fresh volume holds lost+found,
# which initdb refuses. Keep the cluster in a subfolder of the mount.
ENV PGDATA=/var/lib/postgresql/data/pgdata

CMD ["postgres", "-c", "shared_preload_libraries=pgaudit", "-c", "log_line_prefix=%m [%p] %u@%d "]
