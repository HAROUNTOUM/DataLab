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
# The internal model: fill these three (see .env.example for every option).
LLM_BASE_URL=
LLM_MODEL=
LLM_API_KEY=
MESSAGE_LIMIT=30
MAX_MEMBERS=6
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
    print(f"Wrote {ENV_PATH} (mode 600). Fill LLM_BASE_URL, LLM_MODEL and LLM_API_KEY there.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
