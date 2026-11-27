"""The single place a level capture is recorded, shared by flag submission and the final audit."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import CapturedFlag, ChallengeSession, Level
from app.services.progression import apply_capture
from app.services.scoring import recompute_total


def capture_level(db: Session, session: ChallengeSession, participant_id: str, level: Level) -> bool:
    """Record the capture exactly once. Returns False if it already existed (e.g. a retry race)."""
    try:
        with db.begin_nested():
            db.add(
                CapturedFlag(
                    session_id=session.id,
                    level_id=level.id,
                    participant_id=participant_id,
                    points_awarded=level.points,
                )
            )
    except IntegrityError:
        return False
    recompute_total(db, session)
    apply_capture(db, session, level)
    return True
