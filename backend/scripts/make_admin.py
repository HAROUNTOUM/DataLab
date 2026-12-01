"""Create or update the organizer account.

    python -m scripts.make_admin you@example.com            # asks for the password
    ADMIN_PASSWORD=... python -m scripts.make_admin you@example.com

Players have no accounts (they enter with a session code); this is the only login in the system."""

import getpass
import os
import sys

from sqlalchemy import select

from app.db import get_session_factory
from app.models import Participant
from app.security import hash_password

MIN_PASSWORD = 12


def upsert_admin(db, email: str, password: str, name: str = "Organizer") -> str:
    email = email.strip().lower()
    admin = db.scalar(select(Participant).where(Participant.email == email))
    if admin is None:
        admin = Participant(email=email, display_name=name, password_hash=hash_password(password), role="admin")
        db.add(admin)
        action = "created"
    else:
        admin.password_hash, admin.role, admin.is_active = hash_password(password), "admin", True
        action = "updated"
    db.commit()
    return action


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m scripts.make_admin <email>", file=sys.stderr)
        return 2
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    if len(password) < MIN_PASSWORD:
        print(f"Use at least {MIN_PASSWORD} characters.", file=sys.stderr)
        return 1
    with get_session_factory()() as db:
        print(f"Admin {upsert_admin(db, sys.argv[1], password)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
