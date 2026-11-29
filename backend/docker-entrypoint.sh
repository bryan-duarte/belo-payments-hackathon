#!/bin/sh
set -eu

uv run --no-sync python -m core.db.bootstrap
uv run --no-sync alembic -n product upgrade head
uv run --no-sync alembic -n agent upgrade head
uv run --no-sync alembic -n audit upgrade head
exec uv run --no-sync uvicorn api.app:app --host 0.0.0.0 --port "${PORT:-8000}" --timeout-keep-alive 130
