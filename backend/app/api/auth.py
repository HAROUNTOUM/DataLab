from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas import ApiResponse, LoginRequest, TokenOut
from app.security import create_access_token
from app.services.accounts import authenticate
from app.services.rate_limit import LOGIN_LIMITER

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/login", response_model=ApiResponse[TokenOut])
def login(
    body: LoginRequest, request: Request, db: Session = Depends(get_db)
) -> ApiResponse[TokenOut]:
    if not LOGIN_LIMITER.allow(f"{_client_ip(request)}:{body.email.lower()}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts")
    participant = authenticate(db, email=body.email, password=body.password)
    if participant is None or participant.role != "admin":  # players enter with a session code, not here
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    return ApiResponse(
        success=True, data=TokenOut(access_token=create_access_token(participant.id))
    )
