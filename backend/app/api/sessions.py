from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.models import ChallengeSession, Participant
from app.schemas import ApiResponse, SessionOut
from app.services.errors import SessionNotFound
from app.services.sessions import (
    get_or_create_active_session,
    get_owned_session,
    restart_session,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _out(session: ChallengeSession) -> ApiResponse[SessionOut]:
    return ApiResponse(
        success=True,
        data=SessionOut(
            id=session.id,
            current_level=session.current_level,
            total_score=session.total_score,
            status=session.status,
            started_at=session.started_at,
        ),
    )


@router.post("", response_model=ApiResponse[SessionOut])
def create_or_resume(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[SessionOut]:
    return _out(get_or_create_active_session(db, participant.id))


@router.get("/{session_id}", response_model=ApiResponse[SessionOut])
def read_session(
    session_id: str,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[SessionOut]:
    try:
        return _out(get_owned_session(db, participant_id=participant.id, session_id=session_id))
    except SessionNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found") from None


@router.post("/{session_id}/restart", response_model=ApiResponse[SessionOut])
def restart(
    session_id: str,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[SessionOut]:
    try:
        return _out(restart_session(db, participant_id=participant.id, session_id=session_id))
    except SessionNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found") from None
