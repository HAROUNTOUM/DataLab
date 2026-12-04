"""Organizer API for the PROTEUS game."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.api.play import get_llm_transport
from app.config import Settings, get_settings
from app.models import AuditEvent, Participant
from app.proteus import apikeys, human, sessions as S
from app.proteus.errors import NameTaken, NotInSession
from app.proteus.models import (
    PApiKey, PAttempt, PHint, PHold, PIncident, PMember, PMessage, PPurchase, PSession, PSolved, PSuspicion,
)
from app.proteus.llm import check_model
from app.schemas import ApiResponse, StrictModel
from pydantic import Field

router = APIRouter(prefix="/api/play-admin", tags=["play-admin"])


class TeamIn(StrictModel):
    name: str = Field(min_length=2, max_length=60)


class ScoreIn(StrictModel):
    score: int = Field(ge=0, le=100000)


class ClosedIn(StrictModel):
    closed: bool


class ApiKeyIn(StrictModel):
    name: str = Field(min_length=2, max_length=60)


class BulkIn(StrictModel):
    count: int = Field(ge=1, le=100)
    prefix: str = Field(default="Team", min_length=1, max_length=30)


def _get(db: Session, session_id: str) -> PSession:
    session = db.get(PSession, session_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    return session


@router.get("/overview")
def overview(_: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    out = []
    for r in S.ranking(db):
        session = db.scalar(select(PSession).where(PSession.name == r.name))
        members = len(S.list_members(db, session.id))
        out.append({"id": session.id, "rank": r.rank, "name": r.name, "code": S.display_code(session.code), "members": members,
                    "messages_used": session.messages_used, "message_limit": session.message_limit, "flags": r.flags,
                    "score": r.score, "status": session.status, "strikes": session.strikes,
                    "cooldown_until": session.cooldown_until.isoformat() if session.cooldown_until else None})
    return ApiResponse(success=True, data=out)


@router.post("/sessions/bulk", status_code=201)
def bulk(body: BulkIn, admin: Participant = Depends(require_admin), db: Session = Depends(get_db),
         settings: Settings = Depends(get_settings)):
    made = S.bulk_create(db, count=body.count, prefix=body.prefix, message_limit=settings.message_limit)
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_bulk_create", event_data={"count": body.count}))
    db.commit()
    return ApiResponse(success=True, data=[{"name": s.name, "code": S.display_code(s.code)} for s in made])


@router.post("/sessions", status_code=201)
def create_team(body: TeamIn, admin: Participant = Depends(require_admin), db: Session = Depends(get_db),
                settings: Settings = Depends(get_settings)):
    """Make one team. Its session code is its login: the team types it on the home page."""
    try:
        session = S.create_session(db, name=body.name, message_limit=settings.message_limit)
    except NameTaken:
        raise HTTPException(status.HTTP_409_CONFLICT, "A team with that name already exists") from None
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_team_created", event_data={"session": session.id}))
    db.commit()
    return ApiResponse(success=True, data={"id": session.id, "name": session.name, "code": S.display_code(session.code)})


@router.post("/sessions/{session_id}/rotate-code")
def rotate_team_code(session_id: str, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    session = S.rotate_code(db, _get(db, session_id))
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_code_rotated", event_data={"session": session.id}))
    db.commit()
    return ApiResponse(success=True, data={"code": S.display_code(session.code)})


@router.get("/sessions/{session_id}/members")
def team_members(session_id: str, _: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    return ApiResponse(success=True, data=[{"id": p.id, "name": p.display_name} for _m, p in S.list_members(db, session_id)])


@router.delete("/sessions/{session_id}/members/{participant_id}")
def remove_team_member(session_id: str, participant_id: str, admin: Participant = Depends(require_admin),
                       db: Session = Depends(get_db)):
    try:
        S.remove_member(db, _get(db, session_id), participant_id)
    except NotInSession:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found") from None
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_member_removed", event_data={"session": session_id}))
    db.commit()
    return ApiResponse(success=True, data={"removed": True})


@router.get("/model")
def model_status(_: Participant = Depends(require_admin), settings: Settings = Depends(get_settings)):
    """What the organizer needs to check the internal model: configured or not, host and model name. Never the key."""
    from urllib.parse import urlsplit

    return ApiResponse(success=True, data={"configured": settings.llm_configured, "host": urlsplit(settings.llm_base_url).netloc,
                                            "model": settings.llm_model, "has_key": settings.llm_api_key is not None})


@router.post("/model/test")
def model_test(_: Participant = Depends(require_admin), settings: Settings = Depends(get_settings),
               transport=Depends(get_llm_transport)):
    check = check_model(settings, transport=transport)
    return ApiResponse(success=True, data={"ok": check.ok, "category": check.category, "latency_ms": check.latency_ms})


@router.post("/sessions/{session_id}/clear-cooldown")
def clear_cooldown(session_id: str, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    session = _get(db, session_id)
    session.cooldown_until, session.strikes = None, 0
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_cooldown_cleared", event_data={"session": session.id}))
    db.commit()
    return ApiResponse(success=True, data={"cleared": True})


@router.get("/closed")
def get_closed(_: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    return ApiResponse(success=True, data={"closed": S.challenge_closed(db)})


@router.post("/closed")
def set_closed(body: ClosedIn, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    """Close or reopen the challenge for every team at once. Closed: no messages, hints or purchases; results stay readable."""
    S.set_challenge_closed(db, body.closed)
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_challenge_closed", event_data={"closed": body.closed}))
    db.commit()
    return ApiResponse(success=True, data={"closed": body.closed})


@router.post("/sessions/{session_id}/score")
def set_score(session_id: str, body: ScoreIn, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    session = _get(db, session_id)
    before = S.score(db, session.id)
    after = S.set_score(db, session, body.score)
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_score_set", event_data={"session": session.id, "before": before, "after": after}))
    db.commit()
    return ApiResponse(success=True, data={"score": after})


@router.post("/sessions/{session_id}/reset")
def reset(session_id: str, admin: Participant = Depends(require_admin), db: Session = Depends(get_db),
          settings: Settings = Depends(get_settings)):
    session = _get(db, session_id)
    for model in (PMessage, PSolved, PHint, PAttempt, PIncident, PPurchase):
        db.execute(delete(model).where(model.session_id == session.id))
    session.message_limit = settings.message_limit
    session.messages_used, session.status, session.closed_at = 0, "active", None
    session.revealed, session.respect, session.strikes, session.score_adjust = [], 1, 0, 0
    session.cooldown_until, session.last_flag_at = None, None
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_session_reset", event_data={"session": session.id}))
    db.commit()
    return ApiResponse(success=True, data={"reset": True})


@router.get("/incidents")
def incidents(_: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(PIncident).order_by(PIncident.id.desc()).limit(200)).all()
    return ApiResponse(success=True, data=[{"id": i.id, "session_id": i.session_id, "category": i.category, "severity": i.severity,
                                            "action": i.action, "detail": i.detail, "created_at": i.created_at.isoformat()} for i in rows])


@router.get("/suspicion")
def suspicion(_: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.execute(select(PSuspicion, Participant).join(Participant, Participant.id == PSuspicion.participant_id)
                      .order_by(PSuspicion.score.desc()).limit(100)).all()
    return ApiResponse(success=True, data=[{"participant_id": s.participant_id, "name": p.display_name, "score": round(s.score, 1),
                                            "signals": (s.signals or [])[-10:], "allowlisted": s.allowlisted,
                                            "challenge": s.score >= human.CHALLENGE_AT} for s, p in rows])


@router.post("/suspicion/{participant_id}/allowlist")
def allowlist(participant_id: str, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(PSuspicion, participant_id) or PSuspicion(participant_id=participant_id, score=0.0, signals=[])
    row.allowlisted = True
    db.add(row)
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_allowlist", event_data={"target": participant_id}))
    db.commit()
    return ApiResponse(success=True, data={"allowlisted": True})


@router.post("/api-keys", status_code=201)
def create_api_key(body: ApiKeyIn, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    """For an outside dashboard that reads the ranking. The key is in this answer only: store it now."""
    row, raw = apikeys.create_key(db, body.name)
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_api_key_created", event_data={"id": row.id, "name": row.name}))
    db.commit()
    return ApiResponse(success=True, data={"id": row.id, "name": row.name, "prefix": row.prefix, "key": raw})


@router.get("/api-keys")
def list_api_keys(_: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(PApiKey).order_by(PApiKey.id.desc())).all()
    return ApiResponse(success=True, data=[{
        "id": k.id, "name": k.name, "prefix": k.prefix, "created_at": k.created_at.isoformat(),
        "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None, "revoked": k.revoked_at is not None,
    } for k in rows])


@router.delete("/api-keys/{key_id}")
def revoke_api_key(key_id: int, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    if not apikeys.revoke_key(db, key_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Key not found")
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_api_key_revoked", event_data={"id": key_id}))
    db.commit()
    return ApiResponse(success=True, data={"revoked": True})


@router.delete("/sessions/{session_id}")
def delete_team(session_id: str, admin: Participant = Depends(require_admin), db: Session = Depends(get_db)):
    """Remove a team and everything it owns: messages, flags, hints, incidents and its players (no accounts remain)."""
    session = _get(db, session_id)
    member_ids = [m.participant_id for m in db.scalars(select(PMember).where(PMember.session_id == session.id))]
    for model in (PMessage, PSolved, PHint, PAttempt, PIncident, PPurchase):
        db.execute(delete(model).where(model.session_id == session.id))
    if member_ids:
        db.execute(delete(PSuspicion).where(PSuspicion.participant_id.in_(member_ids)))
        db.execute(delete(PHold).where(PHold.participant_id.in_(member_ids)))
        db.execute(delete(AuditEvent).where(AuditEvent.participant_id.in_(member_ids)))
    db.execute(delete(PMember).where(PMember.session_id == session.id))
    session.owner_id = None
    db.flush()
    db.delete(session)
    if member_ids:
        db.execute(delete(Participant).where(Participant.id.in_(member_ids), Participant.role == "player"))
    db.add(AuditEvent(participant_id=admin.id, event_type="p_admin_team_deleted", event_data={"name": session.name}))
    db.commit()
    return ApiResponse(success=True, data={"deleted": True})
