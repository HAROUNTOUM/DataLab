from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.chat.flag_reply import record_form_submission
from app.config import get_settings
from app.models import Participant
from app.schemas import ApiResponse, FlagSubmitOut, FlagSubmitRequest
from app.services.errors import LevelNotFound, SessionInactive, SessionNotFound
from app.services.flag_service import submit_flag
from app.services.rate_limit import FLAG_SUBMIT_LIMITER
from app.services.sessions import get_owned_session

router = APIRouter(prefix="/api/flags", tags=["flags"])


@router.post("/submit", response_model=ApiResponse[FlagSubmitOut])
def submit(
    body: FlagSubmitRequest,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[FlagSubmitOut]:
    if not FLAG_SUBMIT_LIMITER.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many submissions")
    try:
        result = submit_flag(
            db,
            participant_id=participant.id,
            session_id=body.session_id,
            level_sequence=body.level,
            submitted=body.flag,
            pepper=get_settings().flag_pepper,
        )
    except (SessionNotFound, LevelNotFound):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found") from None
    except SessionInactive:
        raise HTTPException(status.HTTP_409_CONFLICT, "Session was restarted") from None
    record_form_submission(
        db,
        get_owned_session(db, participant_id=participant.id, session_id=body.session_id),
        body.level,
        result,
    )
    return ApiResponse(
        success=True,
        data=FlagSubmitOut(
            status=result.status,
            points_awarded=result.points_awarded,
            total_score=result.total_score,
            current_level=result.current_level,
            session_status=result.session_status,
        ),
    )
