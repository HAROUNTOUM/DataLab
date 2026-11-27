from collections.abc import Iterator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_session_factory
from app.models import Participant
from app.security import decode_access_token

_bearer = HTTPBearer(auto_error=False)


def get_db() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session


def get_current_participant(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Participant:
    """Identity always comes from the verified token, never from the request body."""
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    if credentials is None:
        raise unauthorized
    participant_id = decode_access_token(credentials.credentials)
    if participant_id is None:
        raise unauthorized
    participant = db.get(Participant, participant_id)
    if participant is None or not participant.is_active:
        raise unauthorized
    return participant


def require_admin(participant: Participant = Depends(get_current_participant)) -> Participant:
    if participant.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only")
    return participant
