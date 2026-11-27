"""Delete conversation messages older than CONVERSATION_RETENTION_DAYS. Run from cron or a scheduler."""

from app.config import get_settings
from app.db import get_session_factory
from app.services.retention import purge_old_conversations


def main() -> None:
    days = get_settings().conversation_retention_days
    with get_session_factory()() as db:
        removed = purge_old_conversations(db, days=days)
    print(f"Removed {removed} conversation messages older than {days} days.")


if __name__ == "__main__":
    main()
