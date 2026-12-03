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
- The model: one internal OpenAI-compatible endpoint, configured only through environment variables (`LLM_BASE_URL`,
  `LLM_MODEL`, `LLM_API_KEY`, and a few optional ones; see `backend/.env.example`). There are no per-team keys and no
  third-party providers. The key is never stored, returned or logged. Organizers can check the endpoint on `/admin`.

## Run it locally
Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node 22+.

```bash
docker compose up -d db                              # Postgres on localhost:5433

cd backend
uv sync --python 3.12
.venv/bin/python -m scripts.init_env                 # writes backend/.env with random secrets (mode 600)
# edit backend/.env: fill LLM_BASE_URL, LLM_MODEL and LLM_API_KEY (every option is in backend/.env.example)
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

Settings (`backend/.env`, all documented in `backend/.env.example`): `MESSAGE_LIMIT=30`, `MAX_MEMBERS=6`,
`YANI_GRUFFNESS=low|medium|high`, `BOARD_PUBLIC=true`.

## Outside dashboards
A read-only ranking for dashboards such as the kaggle-leaderboard-aggregator is behind API keys created on `/admin`:
see [docs/AGGREGATOR.md](docs/AGGREGATOR.md).

## Tests and tools
```bash
cd backend && .venv/bin/pytest --cov=app                     # includes a 57-string attack corpus against a compromised model
cd frontend && npm test && npm run typecheck && npm run lint
cd backend && .venv/bin/python -m scripts.measure_prompt     # prompt token budget
cd backend && .venv/bin/python -m scripts.probe_llm              # checks the internal model: latency, tokens, valid JSON
```

## Before a public event
Run as a single server process behind HTTPS; disable core dumps on the host; restart the server after the event. Not done yet: Dockerfiles, a strict nonce-based CSP, and Redis-backed limits for
multiple instances.
