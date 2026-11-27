# HEPATOSCAN · DR. NEXUS

An educational CTF: investigate nine planted flaws in a liver-screening ML pipeline through a conversation with
DR. NEXUS (an LLM), capture flags (validated only by the backend), then submit a final audit.
Not a medical tool. See [PLAN.md](PLAN.md) for the design and [docs](docs) for notes.

```
frontend/  Next.js 16 + Tailwind (talks only to its own origin; /api/* is proxied to the backend)
backend/   FastAPI + LangGraph + SQLAlchemy + PostgreSQL
```

## Run it locally

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node 22+.

```bash
# 1. Database (Postgres on localhost:5433)
docker compose up -d db

# 2. Backend
cd backend
uv sync --python 3.12
.venv/bin/python -m scripts.init_env          # writes backend/.env with fresh random secrets
# Edit backend/.env and paste your key as TOKENROUTER_API_KEY (dev-only fallback, ENV=dev)
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.seed flags.local.json   # stores flag HASHES + the audit rubric
.venv/bin/uvicorn app.asgi:app --port 8000

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev                                    # http://localhost:3000  (use -- --port 3001 if busy)
```

If the backend is not on `127.0.0.1:8000`, start the frontend with `BACKEND_URL=http://127.0.0.1:PORT npm run dev`.

`backend/flags.local.json` (git-ignored) maps level number to flag; only salted hashes reach the database.
`backend/.env` is git-ignored and created with mode 600; never commit it.

## Try the whole loop

1. Open the app, **Create an account**, press **Begin investigation**.
2. Hints, status and flag checks work without any LLM key. Free-text questions to NEXUS need a key:
   either `TOKENROUTER_API_KEY` in `backend/.env` (dev only), or on the **Team** page create a team and
   paste the team's key (this is how production works: every team supplies its own).
3. Capture levels 1-9 with the flags (or the flag field / chat), then open **Final audit**.
4. The audit is scored by a rubric (LLM) *and* a deterministic coverage check; both must pass.

## Admin

```bash
cd backend && .venv/bin/python -m scripts.make_admin you@example.com   # after registering that email
```

Then use the API docs at <http://localhost:8000/docs> (Authorize with the token from `/api/auth/login`):
`/api/admin/stats`, `/levels`, `/participants`, `/participants/{id}/reset`, `/final-audits`
and `/final-audits/{id}/decision` (human override of a rejected audit).

## Tests

```bash
cd backend && .venv/bin/pytest --cov=app          # ~270 tests
cd frontend && npm test && npm run typecheck && npm run lint
LIVE_LLM_API_KEY=... backend/.venv/bin/pytest backend/tests/test_live_persona.py -s   # real model, optional
backend/.venv/bin/python -m scripts.probe_llm      # what the free model supports (needs TOKENROUTER_API_KEY)
```

## Security notes

- Flags: salted HMAC hashes server-side; the LLM never sees them; every model reply is checked before it is stored.
- Team API keys: Fernet-encrypted at rest, write-only through the API, redacted from logs, host-allowlisted
  (`LLM_ALLOWED_HOSTS`) so a team cannot aim the server at internal URLs.
- The browser keeps the JWT in `sessionStorage` (cleared when the tab closes). A strict nonce-based CSP and
  HttpOnly cookies are sensible hardening before a public deployment (see Phase 7 in PLAN.md).
- `MEMORY_EXTRACTION_ENABLED=false` removes the extra model call per question if the free tier rate-limits you.

## Known gaps before public deployment (Phase 7)

Dockerfiles for backend/frontend, HTTPS + production CSP, Redis-backed rate limits for multi-instance use,
an admin UI, backups, and a security review pass.
