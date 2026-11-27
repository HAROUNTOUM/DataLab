from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import Conversation, utcnow


def purge_old_conversations(db: Session, *, days: int, now=None) -> int:
    """Delete conversation messages older than `days`. Returns how many rows were removed."""
    if days < 1:
        raise ValueError("days must be at least 1")
    cutoff = (now or utcnow()) - timedelta(days=days)
    result = db.execute(delete(Conversation).where(Conversation.created_at < cutoff))
    db.commit()
    return result.rowcount or 0
