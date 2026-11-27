import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.llm.crypto import encrypt_secret, last4
from app.models import Participant, Team
from app.services.errors import AlreadyInTeam, NotTeamAdmin, TeamNameTaken, TeamNotFound

ADMIN = "admin"
MEMBER = "member"


def create_team(db: Session, participant: Participant, name: str) -> Team:
    if participant.team_id is not None:
        raise AlreadyInTeam()
    team = Team(name=name.strip(), join_code=secrets.token_urlsafe(9))
    db.add(team)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise TeamNameTaken(name) from None
    participant.team_id = team.id
    participant.team_role = ADMIN
    db.commit()
    return team


def join_team(db: Session, participant: Participant, join_code: str) -> Team:
    if participant.team_id is not None:
        raise AlreadyInTeam()
    team = db.scalar(select(Team).where(Team.join_code == join_code.strip()))
    if team is None:
        raise TeamNotFound()
    participant.team_id = team.id
    participant.team_role = MEMBER
    db.commit()
    return team


def get_team(db: Session, participant: Participant) -> Team:
    team = db.get(Team, participant.team_id) if participant.team_id is not None else None
    if team is None:
        raise TeamNotFound()
    return team


def get_admin_team(db: Session, participant: Participant) -> Team:
    team = get_team(db, participant)
    if participant.team_role != ADMIN:
        raise NotTeamAdmin()
    return team


def set_llm_key(
    db: Session,
    team: Team,
    *,
    api_key: str,
    base_url: str | None,
    model: str | None,
    encryption_secret: str,
) -> Team:
    team.llm_api_key_ciphertext = encrypt_secret(api_key, encryption_secret)
    team.llm_key_last4 = last4(api_key)
    team.llm_base_url = base_url
    team.llm_model = model
    db.commit()
    return team


def clear_llm_key(db: Session, team: Team) -> Team:
    team.llm_api_key_ciphertext = None
    team.llm_key_last4 = None
    team.llm_base_url = None
    team.llm_model = None
    db.commit()
    return team
