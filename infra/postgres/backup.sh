#!/bin/sh
# Dump the three Kalendium databases from Railway to ./backups/<timestamp>/.
#
# Run it from your machine with the Postgres service's PUBLIC URL (Railway: Postgres service,
# Settings, Networking, TCP proxy), as the superuser, for example:
#   PG_ADMIN_URL='postgresql://belo:<password>@<proxy-host>:<port>' infra/postgres/backup.sh
#
# Needs pg_dump 17 (macOS: brew install postgresql@17). Restore one database with:
#   pg_restore --clean --if-exists -d '<url>/belo_product' backups/<timestamp>/belo_product.dump
set -eu

: "${PG_ADMIN_URL:?set PG_ADMIN_URL to the Postgres superuser URL without a database name}"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
target="backups/${stamp}"
mkdir -p "${target}"

for database in belo_product belo_agent belo_audit; do
    pg_dump --format=custom --no-owner --file="${target}/${database}.dump" "${PG_ADMIN_URL%/}/${database}"
    echo "dumped ${database} to ${target}/${database}.dump"
done
