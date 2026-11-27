from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.config import get_settings
from app.llm.client import check_key
from app.llm.config import resolve_llm_config
from app.llm.errors import LLMNotConfigured
from app.models import Participant, Team
from app.schemas import ApiResponse
from app.schemas_team import (
    KeyCheckOut,
    LlmKeyRequest,
    LlmStatusOut,
    TeamCreateRequest,
    TeamJoinRequest,
    TeamOut,
)
from app.services import teams as team_service
from app.services.errors import AlreadyInTeam, NotTeamAdmin, TeamNameTaken, TeamNotFound
from app.services.rate_limit import LLM_KEY_TEST_LIMITER, TEAM_JOIN_LIMITER

router = APIRouter(prefix="/api", tags=["team"])


def _team_out(team: Team, participant: Participant) -> ApiResponse[TeamOut]:
    is_admin = participant.team_role == team_service.ADMIN
    return ApiResponse(
        success=True,
        data=TeamOut(
            id=team.id,
            name=team.name,
            role="admin" if is_admin else "member",
            join_code=team.join_code if is_admin else None,
        ),
    )


def _status(team: Team) -> ApiResponse[LlmStatusOut]:
    settings = get_settings()
    try:
        cfg = resolve_llm_config(team, settings)
        out = LlmStatusOut(
            configured=True,
            last4=team.llm_key_last4 if cfg.source == "team" else None,
            model=cfg.model,
            source=cfg.source,
        )
    except LLMNotConfigured:
        out = LlmStatusOut(
            configured=False, last4=None, model=settings.llm_default_model, source="none"
        )
    return ApiResponse(success=True, data=out)


def _team_for(db: Session, participant: Participant, *, admin: bool) -> Team:
    try:
        if admin:
            return team_service.get_admin_team(db, participant)
        return team_service.get_team(db, participant)
    except TeamNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not in a team") from None
    except NotTeamAdmin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Team admin only") from None


@router.post("/teams", response_model=ApiResponse[TeamOut], status_code=201)
def create_team(
    body: TeamCreateRequest,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[TeamOut]:
    try:
        team = team_service.create_team(db, participant, body.name)
    except AlreadyInTeam:
        raise HTTPException(status.HTTP_409_CONFLICT, "You are already in a team") from None
    except TeamNameTaken:
        raise HTTPException(status.HTTP_409_CONFLICT, "Team name already taken") from None
    return _team_out(team, participant)


@router.post("/teams/join", response_model=ApiResponse[TeamOut])
def join_team(
    body: TeamJoinRequest,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[TeamOut]:
    if not TEAM_JOIN_LIMITER.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts")
    try:
        team = team_service.join_team(db, participant, body.join_code)
    except AlreadyInTeam:
        raise HTTPException(status.HTTP_409_CONFLICT, "You are already in a team") from None
    except TeamNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invalid join code") from None
    return _team_out(team, participant)


@router.get("/team", response_model=ApiResponse[TeamOut])
def my_team(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[TeamOut]:
    return _team_out(_team_for(db, participant, admin=False), participant)


@router.get("/team/llm-key", response_model=ApiResponse[LlmStatusOut])
def llm_key_status(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[LlmStatusOut]:
    return _status(_team_for(db, participant, admin=False))


@router.put("/team/llm-key", response_model=ApiResponse[LlmStatusOut])
def set_llm_key(
    body: LlmKeyRequest,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[LlmStatusOut]:
    team = _team_for(db, participant, admin=True)
    team_service.set_llm_key(
        db,
        team,
        api_key=body.api_key.get_secret_value(),
        base_url=body.base_url,
        model=body.model,
        encryption_secret=get_settings().key_encryption_secret.get_secret_value(),
    )
    return _status(team)


@router.delete("/team/llm-key", response_model=ApiResponse[LlmStatusOut])
def delete_llm_key(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[LlmStatusOut]:
    team = _team_for(db, participant, admin=True)
    team_service.clear_llm_key(db, team)
    return _status(team)


@router.post("/team/llm-key/test", response_model=ApiResponse[KeyCheckOut])
def test_llm_key(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[KeyCheckOut]:
    team = _team_for(db, participant, admin=True)
    if not LLM_KEY_TEST_LIMITER.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tests")
    try:
        config = resolve_llm_config(team, get_settings())
    except LLMNotConfigured:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Your team has not configured an API key."
        ) from None
    result = check_key(config)
    return ApiResponse(
        success=True,
        data=KeyCheckOut(ok=result.ok, category=result.category, message=result.message),
    )
