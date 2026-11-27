"""Grant the admin role to an existing participant: python -m scripts.make_admin user@example.com"""

import sys

from sqlalchemy import select

from app.db import get_session_factory
from app.models import Participant


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m scripts.make_admin <email>", file=sys.stderr)
        return 2
    with get_session_factory()() as db:
        participant = db.scalar(select(Participant).where(Participant.email == sys.argv[1].strip().lower()))
        if participant is None:
            print("No participant with that email. Register first.", file=sys.stderr)
            return 1
        participant.role = "admin"
        db.commit()
    print("Admin role granted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
