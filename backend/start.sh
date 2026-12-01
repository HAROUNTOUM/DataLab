#!/usr/bin/env sh
# Hosted start: migrate, seed the flags (idempotent), then serve with ONE worker (the key vault is process memory).
set -e
python -m alembic upgrade head
if [ -n "$PROTEUS_FLAGS_JSON" ]; then python -m scripts.seed_proteus; fi
if [ -n "$ADMIN_EMAIL" ] && [ -n "$ADMIN_PASSWORD" ]; then python -m scripts.make_admin "$ADMIN_EMAIL" || echo "WARNING: organizer account not created (ADMIN_PASSWORD needs at least 12 characters). Starting anyway."; fi
exec python -m uvicorn app.asgi:app --host 0.0.0.0 --port "${PORT:-8000}"
