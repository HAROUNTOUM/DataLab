"""Seed levels and flag hashes.

Usage: python -m scripts.seed [path/to/flags.local.json]
The flags file maps level number -> flag string, is git-ignored, and is never read by the app at runtime.
"""

import json
import sys
from pathlib import Path

from app.config import get_settings
from app.db import get_session_factory
from app.seed import seed_levels, seed_rubric


def main() -> None:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "flags.local.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    flags = {int(k): v for k, v in raw.items()}
    with get_session_factory()() as db:
        seed_levels(db, flags, get_settings().flag_pepper)
        seed_rubric(db)
    print(f"Seeded {len(flags)} levels (hashes only) and the audit rubric.")


if __name__ == "__main__":
    main()
