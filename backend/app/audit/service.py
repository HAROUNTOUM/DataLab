"""Final audit gate. Only this module (and the admin override) can accept an audit."""

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import assessment as assess
from app.audit.coverage import covered_levels, missing_levels
from app.config import Settings
from app.llm.client import classify_exception
from app.llm.errors import LLMUnavailable
from app.models import (
    AuditEvent,
    AuditRubric,
    ChallengeSession,
    FinalAuditSubmission,
    Level,
    Participant,
)
from app.services.capture import capture_level
from app.services.errors import (
    AuditAlreadyAccepted,
    AuditAttemptsExhausted,
    AuditNotAvailable,
    SessionInactive,
)
from app.services.progression import FINAL_LEVEL_SEQUENCE, REGULAR_LEVEL_COUNT, captured_regular_count
from app.services.sessions import RESTARTED, get_owned_session

MAX_ATTEMPTS = 5
COUNTED = ("accepted", "rejected")


@dataclass(frozen=True)
class AuditResult:
    submission_id: str
    status: str
    criteria: list[dict]
    missing_levels: list[int]
    points_awarded: int
    total_score: int
    attempts_remaining: int


def _active_rubric(db: Session) -> AuditRubric:
    rubric = db.scalar(select(AuditRubric).where(AuditRubric.is_active.is_(True)))
    if rubric is None:
        raise RuntimeError("No active audit rubric; run the seed script")
    return rubric


def _attempts(db: Session, session_id: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(FinalAuditSubmission)
            .where(FinalAuditSubmission.session_id == session_id, FinalAuditSubmission.status.in_(COUNTED))
        )
        or 0
    )


def ensure_audit_open(db: Session, session: ChallengeSession) -> None:
    if session.status == RESTARTED:
        raise SessionInactive(session.id)
    if session.final_audit_accepted or session.status == "completed":
        raise AuditAlreadyAccepted(session.id)
    if session.current_level < FINAL_LEVEL_SEQUENCE or captured_regular_count(db, session) < REGULAR_LEVEL_COUNT:
        raise AuditNotAvailable(session.id)


def accept_audit(db: Session, session: ChallengeSession, participant_id: str) -> int:
    """Unlock and award the final level through the same capture path as every other flag."""
    final = db.scalar(select(Level).where(Level.is_final.is_(True), Level.challenge_id == session.challenge_id))
    session.final_audit_accepted = True
    if final is not None and capture_level(db, session, participant_id, final):
        return final.points
    return 0


def submit_final_audit(
    db: Session,
    *,
    participant: Participant,
    session_id: str,
    text: str,
    llm_provider: Callable[[], assess.Any],
    settings: Settings,
) -> AuditResult:
    session = get_owned_session(db, participant_id=participant.id, session_id=session_id)
    ensure_audit_open(db, session)
    if _attempts(db, session.id) >= MAX_ATTEMPTS:
        raise AuditAttemptsExhausted(session.id)

    rubric = _active_rubric(db)
    criteria = list(rubric.criteria)
    titles = {c["id"]: c["title"] for c in criteria}
    covered = covered_levels(text)

    llm = llm_provider()  # LLMNotConfigured propagates before anything is stored
    submission = FinalAuditSubmission(
        session_id=session.id,
        participant_id=participant.id,
        audit_text=text,
        rubric_version=rubric.version,
        status="assessment_failed",
        coverage=sorted(covered),
    )
    db.add(submission)
    db.commit()  # keep the attempt on record even if assessment fails

    try:
        raw = assess.assess_raw(llm, text, criteria)
    except Exception as exc:  # noqa: BLE001 - only a coarse category is kept
        raise LLMUnavailable(classify_exception(exc)) from None
    results = assess.validate_assessment(raw, [c["id"] for c in criteria])
    if results is None:
        raise LLMUnavailable("provider_unavailable")

    accepted = assess.decide(results, covered)
    submission.assessment = {"criteria": results}
    submission.status = "accepted" if accepted else "rejected"
    points = accept_audit(db, session, participant.id) if accepted else 0
    db.add(
        AuditEvent(
            participant_id=participant.id,
            session_id=session.id,
            event_type="final_audit_accepted" if accepted else "final_audit_rejected",
            event_data={"submission": submission.id, "rubric_version": rubric.version},
        )
    )
    db.commit()
    return AuditResult(
        submission_id=submission.id,
        status=submission.status,
        criteria=[{**r, "title": titles[r["id"]]} for r in results],
        missing_levels=missing_levels(text),
        points_awarded=points,
        total_score=session.total_score,
        attempts_remaining=max(0, MAX_ATTEMPTS - _attempts(db, session.id)),
    )
