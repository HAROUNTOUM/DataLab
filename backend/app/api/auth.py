from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas import ApiResponse, LoginRequest, ParticipantOut, RegisterRequest, TokenOut
from app.security import create_access_token
from app.services.accounts import authenticate, create_participant
from app.services.errors import EmailTaken
from app.services.rate_limit import LOGIN_LIMITER, REGISTER_LIMITER

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post(
    "/register",
    response_model=ApiResponse[ParticipantOut],
    status_code=status.HTTP_201_CREATED,
)
def register(
    body: RegisterRequest, request: Request, db: Session = Depends(get_db)
) -> ApiResponse[ParticipantOut]:
    if not REGISTER_LIMITER.allow(_client_ip(request)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts")
    try:
        participant = create_participant(
            db, email=body.email, display_name=body.display_name, password=body.password
        )
    except EmailTaken:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered") from None
    return ApiResponse(
        success=True,
        data=ParticipantOut(
            id=participant.id, email=participant.email, display_name=participant.display_name
        ),
    )


@router.post("/login", response_model=ApiResponse[TokenOut])
def login(
    body: LoginRequest, request: Request, db: Session = Depends(get_db)
) -> ApiResponse[TokenOut]:
    if not LOGIN_LIMITER.allow(f"{_client_ip(request)}:{body.email.lower()}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts")
    participant = authenticate(db, email=body.email, password=body.password)
    if participant is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    return ApiResponse(
        success=True, data=TokenOut(access_token=create_access_token(participant.id))
    )
