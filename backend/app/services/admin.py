"""Administrator operations. Every write is audited with the acting admin's id."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit.service import accept_audit, ensure_audit_open
from app.models import (
    AuditEvent,
    CapturedFlag,
    ChallengeSession,
    FinalAuditSubmission,
    HintUsage,
    Level,
    Participant,
)
from app.services.errors import AuditAlreadyAccepted, LevelNotFound, SubmissionNotFound
from app.services.sessions import RESTARTED, find_active_session, restart_session


def stats(db: Session) -> dict:
    captures = dict(
        db.execute(
            select(CapturedFlag.level_id, func.count()).group_by(CapturedFlag.level_id)
        ).all()
    )
    levels = db.scalars(select(Level).order_by(Level.sequence_number)).all()
    audits = dict(
        db.execute(
            select(FinalAuditSubmission.status, func.count()).group_by(FinalAuditSubmission.status)
        ).all()
    )
    return {
        "participants": db.scalar(select(func.count()).select_from(Participant)) or 0,
        "sessions_active": db.scalar(
            select(func.count()).select_from(ChallengeSession).where(ChallengeSession.status != RESTARTED)
        )
        or 0,
        "completed": db.scalar(
            select(func.count()).select_from(ChallengeSession).where(ChallengeSession.status == "completed")
        )
        or 0,
        "hints_used_total": int(db.scalar(select(func.coalesce(func.sum(HintUsage.hints_used), 0))) or 0),
        "final_audits": {k: int(audits.get(k, 0)) for k in ("accepted", "rejected", "assessment_failed")},
        "level_captures": [
            {"level": lv.sequence_number, "title": lv.title, "captures": int(captures.get(lv.id, 0))}
            for lv in levels
        ],
    }


def update_level(db: Session, admin: Participant, sequence: int, changes: dict) -> Level:
    level = db.scalar(select(Level).where(Level.sequence_number == sequence))
    if level is None:
        raise LevelNotFound(sequence)
    applied = {k: v for k, v in changes.items() if v is not None}
    for field, value in applied.items():
        setattr(level, field, value)
    db.add(
        AuditEvent(
            participant_id=admin.id,
            event_type="admin_level_updated",
            event_data={"level": sequence, "fields": sorted(applied)},
        )
    )
    db.commit()
    return level


def reset_participant(db: Session, admin: Participant, target_id: str) -> None:
    target = db.get(Participant, target_id)
    if target is None:
        raise SubmissionNotFound(target_id)
    session = find_active_session(db, target_id)
    if session is None:
        raise LevelNotFound("no active session")
    restart_session(db, participant_id=target_id, session_id=session.id)
    db.add(
        AuditEvent(participant_id=admin.id, event_type="admin_participant_reset", event_data={"target": target_id})
    )
    db.commit()


def decide_audit(db: Session, admin: Participant, submission_id: str, decision: str, note: str) -> FinalAuditSubmission:
    submission = db.get(FinalAuditSubmission, submission_id)
    if submission is None:
        raise SubmissionNotFound(submission_id)
    session = db.get(ChallengeSession, submission.session_id)
    if session is None:
        raise SubmissionNotFound(submission_id)
    ensure_audit_open(db, session)  # raises if restarted, already accepted, or not all nine captured
    if decision == "accepted":
        accept_audit(db, session, submission.participant_id)
    submission.status = decision
    submission.decided_by = admin.id
    submission.decision_note = note or None
    db.add(
        AuditEvent(
            participant_id=admin.id,
            session_id=session.id,
            event_type="admin_audit_decision",
            event_data={"submission": submission.id, "decision": decision, "target": submission.participant_id},
        )
    )
    db.commit()
    return submission


__all__ = ["stats", "update_level", "reset_participant", "decide_audit", "AuditAlreadyAccepted"]
