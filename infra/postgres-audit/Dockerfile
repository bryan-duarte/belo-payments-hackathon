# Postgres 17 with pgaudit for the append-only agent history (CER-63).
FROM postgres:17

RUN apt-get update \
    && apt-get install -y --no-install-recommends "postgresql-${PG_MAJOR}-pgaudit" \
    && rm -rf /var/lib/apt/lists/*
