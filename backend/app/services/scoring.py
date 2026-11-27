from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CapturedFlag, ChallengeSession


def recompute_total(db: Session, session: ChallengeSession) -> int:
    """The score is always derived from captured flags, never incremented in place."""
    total = db.scalar(
        select(func.coalesce(func.sum(CapturedFlag.points_awarded), 0)).where(
            CapturedFlag.session_id == session.id
        )
    )
    session.total_score = int(total or 0)
    return session.total_score
