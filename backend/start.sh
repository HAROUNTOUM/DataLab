#!/usr/bin/env sh
# Hosted start: migrate, seed the flags (idempotent), then serve with ONE worker (the key vault is process memory).
set -e
python -m alembic upgrade head
if [ -n "$PROTEUS_FLAGS_JSON" ]; then python -m scripts.seed_proteus; fi
exec python -m uvicorn app.asgi:app --host 0.0.0.0 --port "${PORT:-8000}"
