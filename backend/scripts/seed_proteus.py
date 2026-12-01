"""Seed the six PROTEUS flags (hash + encrypted copy).  Usage: python -m scripts.seed_proteus [flags.proteus.local.json]"""

import json
import os
import sys
from pathlib import Path

from app.config import get_settings
from app.db import get_session_factory
from app.proteus.seed import seed_proteus_levels


def main() -> None:
    inline = os.environ.get("PROTEUS_FLAGS_JSON")  # hosted deploys pass the flags as a secret instead of a file
    if inline:
        flags = json.loads(inline)
    else:
        path = Path(sys.argv[1] if len(sys.argv) > 1 else "flags.proteus.local.json")
        flags = json.loads(path.read_text(encoding="utf-8"))
    settings = get_settings()
    with get_session_factory()() as db:
        seed_proteus_levels(db, flags, pepper=settings.flag_pepper,
                            encryption_secret=settings.key_encryption_secret.get_secret_value())
    print(f"Seeded {len(flags)} PROTEUS flags (hash and encrypted copy only).")


if __name__ == "__main__":
    main()
