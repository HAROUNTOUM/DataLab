# PROTEUS · interview Yani

A chatbot CTF for a beginner datathon. A team interviews **Yani**, the blunt lead researcher of Project PROTEUS
(a Random Forest that classifies protein families), about every step of the modeling pipeline, works out what went
wrong, and earns six flags by explaining findings in its own words. Yani judges the explanations himself; the backend
verifies each pass and is the only thing that issues flags. Design and decisions: [docs/PROTEUS_PLAN.md](docs/PROTEUS_PLAN.md).

```
frontend/  Next.js 16 + Tailwind: one-page game (/), ranking board (/board), organizers' page (/admin)
backend/   FastAPI + SQLAlchemy + PostgreSQL; content in backend/app/data/proteus/
```

## How it works
- No player accounts. Organizers sign in at `/admin` (the only password login), create teams there, and each team gets a
  session code. A team types the code and a display name on the home page to enter; the same code and name later
  return to the same teammate. One shared session per team, 30 messages in total, no restart.
- Six findings, any order. A flag needs the evidence to have been revealed in an earlier message and a real quote from
  the player. Hints cost 10 then 20 points. Score = 100 per flag minus hints.
- Security: input sanitizer + multilingual attack pre-filter (code), output guard (flags, canary, prompt fragments, locked
  facts, banned terms), strike ladder (Yani deflects, then Lab Security cooldowns), AI-player detection (press-and-hold
  for 2 s checked on the server clock, timing, canary, telemetry counts). Detection only challenges and flags for review.
- API keys: in `team_memory` mode each team pastes its own free TokenRouter and/or Groq key; keys live in server memory
  only (never the database, files or logs), TokenRouter is primary and Groq the fallback. A restart removes the keys.

## Run it locally
Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node 22+.

```bash
docker compose up -d db                              # Postgres on localhost:5433

cd backend
uv sync --python 3.12
.venv/bin/python -m scripts.init_env                 # writes backend/.env with random secrets (mode 600)
# edit backend/.env: TOKENROUTER_API_KEY=<your key>  (and GROQ_API_KEY=... if you have one) for KEY_MODE=dev_shared
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.seed_proteus             # flags from flags.proteus.local.json (gitignored): hash + encrypted copy
.venv/bin/uvicorn app.asgi:app --port 8000           # ONE process: the key vault is process memory

cd ../frontend && npm install && npm run dev         # http://localhost:3000 (add -- --port 3002 if busy)
```

Make the organizer account (the only login), then create the teams on `/admin` and hand each team its code:

```bash
cd backend && ADMIN_PASSWORD='a-long-passphrase' .venv/bin/python -m scripts.make_admin you@example.com
# open /admin, sign in, "Create a team" (or "Create many teams at once"), and give each team its code
```
On a hosted deploy set `ADMIN_EMAIL` and `ADMIN_PASSWORD` as environment variables; `start.sh` creates the account at boot.

Settings (`backend/.env`): `KEY_MODE=dev_shared|team_memory`, `MESSAGE_LIMIT=30`, `MAX_MEMBERS=6`,
`YANI_GRUFFNESS=low|medium|high`, `BOARD_PUBLIC=true`.
For the event use `KEY_MODE=team_memory`; for testing, `dev_shared` uses the keys from `.env` for every session.

## Tests and tools
```bash
cd backend && .venv/bin/pytest --cov=app                     # includes a 57-string attack corpus against a compromised model
cd frontend && npm test && npm run typecheck && npm run lint
cd backend && .venv/bin/python -m scripts.measure_prompt     # prompt token budget
cd backend && TOKENROUTER_API_KEY=... GROQ_API_KEY=... .venv/bin/python -m scripts.probe_providers   # latency, tokens, valid JSON
```

## Before a public event
Run as a single server process behind HTTPS; use `KEY_MODE=team_memory`; disable core dumps on the host; tell teams to
create fresh free keys and delete them afterwards; restart the server after the event. Not done yet: Dockerfiles, a strict
nonce-based CSP, Redis-backed limits for multiple instances, and probing Groq (no key was available while building).
