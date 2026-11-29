"""Create backend/.env with fresh random secrets. Refuses to overwrite an existing file.

    python -m scripts.init_env

Secrets are written to the file only, never printed.
"""

import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
TEMPLATE = """ENV=dev
DATABASE_URL=postgresql+psycopg://hepatoscan:hepatoscan@localhost:5433/hepatoscan
JWT_SECRET={jwt}
FLAG_PEPPER={pepper}
KEY_ENCRYPTION_SECRET={fernet}
# Developer-only fallback key (used only when ENV=dev and a team has no key). Paste yours here.
TOKENROUTER_API_KEY=
LLM_DEFAULT_BASE_URL=https://api.tokenrouter.com/v1
LLM_DEFAULT_MODEL=deepseek/deepseek-v4.1-flash-1017-free
GROQ_API_KEY=
# dev_shared: use the keys above for every session. team_memory: each team connects its own keys (event mode).
KEY_MODE=dev_shared
MESSAGE_LIMIT=30
MAX_MEMBERS=6
SELF_SERVICE_SESSIONS=false
YANI_GRUFFNESS=medium
BOARD_PUBLIC=true
"""


def main() -> int:
    if ENV_PATH.exists():
        print(f"{ENV_PATH} already exists; leaving it untouched.", file=sys.stderr)
        return 1
    ENV_PATH.write_text(
        TEMPLATE.format(
            jwt=secrets.token_urlsafe(48),
            pepper=secrets.token_urlsafe(48),
            fernet=Fernet.generate_key().decode(),
        ),
        encoding="utf-8",
    )
    ENV_PATH.chmod(0o600)
    print(f"Wrote {ENV_PATH} (mode 600). Add your TOKENROUTER_API_KEY there for local testing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
