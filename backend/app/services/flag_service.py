"""Deterministic flag validation. The LLM never calls or influences this code."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.flags import verify_flag
from app.models import AuditEvent, CapturedFlag, Level
from app.services.errors import LevelNotFound, SessionInactive
from app.services.capture import capture_level
from app.services.progression import is_unlocked
from app.services.sessions import RESTARTED, get_owned_session

Status = Literal["correct", "incorrect", "already_captured", "locked"]


@dataclass(frozen=True)
class SubmissionResult:
    status: Status
    points_awarded: int
    total_score: int
    current_level: int
    session_status: str


def _audit(db: Session, participant_id: str, session_id: str, event_type: str, level: int) -> None:
    # Never store the submitted text: a participant might paste something sensitive.
    db.add(
        AuditEvent(
            participant_id=participant_id,
            session_id=session_id,
            event_type=event_type,
            event_data={"level": level},
        )
    )


def submit_flag(
    db: Session,
    *,
    participant_id: str,
    session_id: str,
    level_sequence: int,
    submitted: str,
    pepper: str,
) -> SubmissionResult:
    session = get_owned_session(db, participant_id=participant_id, session_id=session_id)
    if session.status == RESTARTED:
        raise SessionInactive(session_id)

    level = db.scalar(
        select(Level).where(
            Level.sequence_number == level_sequence,
            Level.challenge_id == session.challenge_id,
            Level.enabled.is_(True),
        )
    )
    if level is None:
        raise LevelNotFound(level_sequence)

    def result(status: Status, points: int = 0) -> SubmissionResult:
        return SubmissionResult(
            status=status,
            points_awarded=points,
            total_score=session.total_score,
            current_level=session.current_level,
            session_status=session.status,
        )

    if not is_unlocked(session, level):
        return result("locked")

    if not verify_flag(submitted, level.flag_hash, pepper):
        _audit(db, participant_id, session.id, "flag_rejected", level_sequence)
        db.commit()
        return result("incorrect")

    already = db.scalar(
        select(CapturedFlag.id).where(
            CapturedFlag.session_id == session.id, CapturedFlag.level_id == level.id
        )
    )
    if already is not None:
        return result("already_captured")

    if not capture_level(db, session, participant_id, level):
        return result("already_captured")
    _audit(db, participant_id, session.id, "flag_accepted", level_sequence)
    db.commit()
    return result("correct", level.points)
