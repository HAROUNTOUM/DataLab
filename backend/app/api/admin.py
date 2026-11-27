from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.models import ChallengeSession, FinalAuditSubmission, Level, Participant, Team
from app.schemas import ApiResponse
from app.schemas_admin import (
    DecisionRequest,
    FinalAuditAdminOut,
    LevelAdminOut,
    LevelPatch,
    ParticipantAdminOut,
    ResetRequest,
    StatsOut,
)
from app.services import admin as admin_service
from app.services.errors import (
    AuditAlreadyAccepted,
    AuditNotAvailable,
    LevelNotFound,
    SessionInactive,
    SubmissionNotFound,
)
from app.services.sessions import find_active_session

router = APIRouter(prefix="/api/admin", tags=["admin"])

PARTICIPANT_LIMIT = 200


def _level_out(level: Level) -> LevelAdminOut:
    return LevelAdminOut(
        sequence_number=level.sequence_number,
        title=level.title,
        difficulty=level.difficulty,
        description=level.description,
        points=level.points,
        is_final=level.is_final,
        enabled=level.enabled,
    )


@router.get("/stats", response_model=ApiResponse[StatsOut])
def stats(_: Participant = Depends(require_admin), db: Session = Depends(get_db)) -> ApiResponse[StatsOut]:
    return ApiResponse(success=True, data=StatsOut(**admin_service.stats(db)))


@router.get("/levels", response_model=ApiResponse[list[LevelAdminOut]])
def levels(_: Participant = Depends(require_admin), db: Session = Depends(get_db)) -> ApiResponse[list[LevelAdminOut]]:
    rows = db.scalars(select(Level).order_by(Level.sequence_number)).all()
    return ApiResponse(success=True, data=[_level_out(lv) for lv in rows])


@router.patch("/levels/{sequence}", response_model=ApiResponse[LevelAdminOut])
def patch_level(
    sequence: int,
    body: LevelPatch,
    admin: Participant = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[LevelAdminOut]:
    try:
        level = admin_service.update_level(db, admin, sequence, body.model_dump())
    except LevelNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Level not found") from None
    return ApiResponse(success=True, data=_level_out(level))


@router.get("/participants", response_model=ApiResponse[list[ParticipantAdminOut]])
def participants(
    _: Participant = Depends(require_admin), db: Session = Depends(get_db)
) -> ApiResponse[list[ParticipantAdminOut]]:
    rows = db.scalars(select(Participant).order_by(Participant.created_at).limit(PARTICIPANT_LIMIT)).all()
    out = []
    for p in rows:
        session: ChallengeSession | None = find_active_session(db, p.id)
        team = db.get(Team, p.team_id) if p.team_id is not None else None
        out.append(
            ParticipantAdminOut(
                id=p.id,
                display_name=p.display_name,
                email=p.email,
                team=team.name if team else None,
                total_score=session.total_score if session else 0,
                session_status=session.status if session else None,
            )
        )
    return ApiResponse(success=True, data=out)


@router.post("/participants/{participant_id}/reset", response_model=ApiResponse[dict[str, bool]])
def reset(
    participant_id: str,
    body: ResetRequest,
    admin: Participant = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    try:
        admin_service.reset_participant(db, admin, participant_id)
    except (SubmissionNotFound, LevelNotFound):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Participant or active session not found") from None
    return ApiResponse(success=True, data={"reset": True})


@router.get("/final-audits", response_model=ApiResponse[list[FinalAuditAdminOut]])
def final_audits(
    status_filter: Literal["accepted", "rejected", "assessment_failed"] | None = None,
    _: Participant = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[list[FinalAuditAdminOut]]:
    query = (
        select(FinalAuditSubmission, Participant.display_name)
        .join(Participant, Participant.id == FinalAuditSubmission.participant_id)
        .order_by(FinalAuditSubmission.created_at.desc())
        .limit(PARTICIPANT_LIMIT)
    )
    if status_filter:
        query = query.where(FinalAuditSubmission.status == status_filter)
    return ApiResponse(
        success=True,
        data=[
            FinalAuditAdminOut(
                id=s.id,
                display_name=name,
                status=s.status,
                created_at=s.created_at,
                audit=s.audit_text,
                coverage=list(s.coverage or []),
                decision_note=s.decision_note,
            )
            for s, name in db.execute(query).all()
        ],
    )


@router.post("/final-audits/{submission_id}/decision", response_model=ApiResponse[dict[str, str]])
def decide(
    submission_id: str,
    body: DecisionRequest,
    admin: Participant = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    try:
        sub = admin_service.decide_audit(db, admin, submission_id, body.decision, body.note)
    except SubmissionNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Submission not found") from None
    except (AuditAlreadyAccepted, AuditNotAvailable, SessionInactive):
        raise HTTPException(status.HTTP_409_CONFLICT, "This submission can no longer be decided") from None
    return ApiResponse(success=True, data={"status": sub.status})
