#!/usr/bin/env sh
# Hosted start: migrate, seed the flags (idempotent), then serve with ONE worker (the key vault is process memory).
set -e
case "$DATABASE_URL" in
  *localhost*|*127.0.0.1*|"")
    echo "ERROR: DATABASE_URL points at this machine or is empty. Set it to the Internal Database URL of the Render Postgres (Render dashboard > proteus-db > Connections), not the local .env value."
    exit 1 ;;
esac
python -m alembic upgrade head
if [ -n "$PROTEUS_FLAGS_JSON" ]; then python -m scripts.seed_proteus; fi
if [ -n "$ADMIN_EMAIL" ] && [ -n "$ADMIN_PASSWORD" ]; then python -m scripts.make_admin "$ADMIN_EMAIL" || echo "WARNING: organizer account not created (ADMIN_PASSWORD needs at least 12 characters). Starting anyway."; fi
exec python -m uvicorn app.asgi:app --host 0.0.0.0 --port "${PORT:-8000}"
