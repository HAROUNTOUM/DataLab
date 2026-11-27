from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent, ChallengeSession
from app.services.errors import SessionNotFound

RESTARTED = "restarted"


def _active_query(participant_id: str):
    return (
        select(ChallengeSession)
        .where(
            ChallengeSession.participant_id == participant_id,
            ChallengeSession.status != RESTARTED,
        )
        .order_by(ChallengeSession.started_at.desc())
        .limit(1)
    )


def find_active_session(db: Session, participant_id: str) -> ChallengeSession | None:
    return db.scalar(_active_query(participant_id))


def get_or_create_active_session(db: Session, participant_id: str) -> ChallengeSession:
    existing = find_active_session(db, participant_id)
    if existing is not None:
        return existing
    session = ChallengeSession(participant_id=participant_id)
    db.add(session)
    db.add(
        AuditEvent(
            participant_id=participant_id,
            session_id=session.id,
            event_type="session_started",
        )
    )
    db.commit()
    return session


def get_owned_session(db: Session, *, participant_id: str, session_id: str) -> ChallengeSession:
    session = db.get(ChallengeSession, session_id)
    if session is None or session.participant_id != participant_id:
        raise SessionNotFound(session_id)
    return session


def restart_session(db: Session, *, participant_id: str, session_id: str) -> ChallengeSession:
    """Retire the old session (captured flags and audit history are kept) and start a new one."""
    old = get_owned_session(db, participant_id=participant_id, session_id=session_id)
    old.status = RESTARTED
    new = ChallengeSession(participant_id=participant_id)
    db.add(new)
    db.add(
        AuditEvent(
            participant_id=participant_id,
            session_id=old.id,
            event_type="session_restarted",
            event_data={"new_session_id": new.id, "score_at_restart": old.total_score},
        )
    )
    db.commit()
    return new
