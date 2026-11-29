"""Ranking board for teams: read-only, team names only."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import Settings, get_settings
from app.models import Participant
from app.proteus import sessions as S
from app.schemas import ApiResponse
from app.security import decode_access_token

router = APIRouter(prefix="/api", tags=["board"])
_bearer = HTTPBearer(auto_error=False)
TOTAL = 6


@router.get("/board")
def board(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db),
          settings: Settings = Depends(get_settings)):
    if not settings.board_public:
        pid = decode_access_token(credentials.credentials) if credentials else None
        user = db.get(Participant, pid) if pid else None
        if user is None or user.role != "admin":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "The board is for organizers only")
    rows = [{"rank": r.rank, "name": r.name, "flags": r.flags, "flags_total": TOTAL, "score": r.score,
             "messages_used": r.messages_used, "last_flag_at": r.last_flag_at.isoformat() if r.last_flag_at else None,
             "status": r.status} for r in S.ranking(db)]
    return ApiResponse(success=True, data=rows)
