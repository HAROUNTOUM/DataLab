from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Participant
from app.security import hash_password, verify_password
from app.services.errors import EmailTaken

# Verified against when the email is unknown, so timing does not reveal account existence.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def create_participant(
    db: Session, *, email: str, display_name: str, password: str
) -> Participant:
    participant = Participant(
        email=_normalize_email(email),
        display_name=display_name.strip(),
        password_hash=hash_password(password),
    )
    db.add(participant)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise EmailTaken(email) from exc
    return participant


def authenticate(db: Session, *, email: str, password: str) -> Participant | None:
    participant = db.scalar(
        select(Participant).where(Participant.email == _normalize_email(email))
    )
    if participant is None:
        verify_password(password, _DUMMY_HASH)
        return None
    if not verify_password(password, participant.password_hash) or not participant.is_active:
        return None
    return participant
