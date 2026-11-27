from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CapturedFlag, ChallengeSession, Level, utcnow

REGULAR_LEVEL_COUNT = 9
FINAL_LEVEL_SEQUENCE = 10


def is_unlocked(session: ChallengeSession, level: Level) -> bool:
    if level.is_final:
        return session.final_audit_accepted and session.current_level >= FINAL_LEVEL_SEQUENCE
    return level.sequence_number <= session.current_level


def captured_regular_count(db: Session, session: ChallengeSession) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(CapturedFlag)
            .join(Level, Level.id == CapturedFlag.level_id)
            .where(CapturedFlag.session_id == session.id, Level.is_final.is_(False))
        )
        or 0
    )


def apply_capture(db: Session, session: ChallengeSession, level: Level) -> None:
    if level.is_final:
        session.status = "completed"
        session.completed_at = utcnow()
        return
    session.current_level = min(
        max(session.current_level, level.sequence_number + 1), FINAL_LEVEL_SEQUENCE
    )
    if captured_regular_count(db, session) >= REGULAR_LEVEL_COUNT:
        session.status = "final_audit_available"
        session.current_level = FINAL_LEVEL_SEQUENCE
