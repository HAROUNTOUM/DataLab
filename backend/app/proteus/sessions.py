"""Team sessions: creation, session codes, membership, message budget, scoring, hints, ranking."""

import secrets
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Participant, utcnow
from app.proteus import content
from app.proteus.errors import (
    AlreadyInSession,
    BudgetExhausted,
    CodeLocked,
    InvalidCode,
    NameTaken,
    NotInSession,
    NotOwner,
    SessionClosed,
    SessionFull,
)
from app.proteus.models import PHint, PMember, PSession, PSolved
from app.services.rate_limit import SlidingWindowLimiter

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
CODE_LENGTH = 8
FLAG_POINTS = 100
CODE_ATTEMPTS = SlidingWindowLimiter(max_events=5, window_seconds=600)
CODE_ATTEMPTS_IP = SlidingWindowLimiter(max_events=30, window_seconds=600)


def display_code(code: str) -> str:
    return f"{code[:4]}-{code[4:]}"


def normalize_code(raw: str) -> str:
    return "".join(ch for ch in raw.upper() if ch.isalnum())


def _new_code(db: Session) -> str:
    for _ in range(50):
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        if db.scalar(select(PSession.id).where(PSession.code == code)) is None:
            return code
    raise RuntimeError("could not generate a unique code")


def create_session(db: Session, *, name: str, owner: Participant | None, message_limit: int = 30) -> PSession:
    if owner is not None and get_membership(db, owner.id) is not None:
        raise AlreadyInSession()
    session = PSession(name=name.strip(), code=_new_code(db), owner_id=owner.id if owner else None,
                       message_limit=message_limit)
    db.add(session)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise NameTaken(name) from None
    if owner is not None:
        db.add(PMember(session_id=session.id, participant_id=owner.id, role="owner"))
    db.commit()
    return session


def bulk_create(db: Session, *, count: int, prefix: str = "Team", message_limit: int = 30) -> list[PSession]:
    existing = int(db.scalar(select(func.count()).select_from(PSession)) or 0)
    created = []
    for i in range(1, count + 1):
        created.append(create_session(db, name=f"{prefix} {existing + i:02d}", owner=None, message_limit=message_limit))
    return created


def get_membership(db: Session, participant_id: str) -> PMember | None:
    return db.scalar(select(PMember).where(PMember.participant_id == participant_id))


def require_session(db: Session, participant: Participant) -> tuple[PSession, PMember]:
    member = get_membership(db, participant.id)
    session = db.get(PSession, member.session_id) if member else None
    if member is None or session is None:
        raise NotInSession()
    return session, member


def join_by_code(db: Session, participant: Participant, raw_code: str, *, ip: str, max_members: int) -> PSession:
    if not CODE_ATTEMPTS.allow(participant.id) or not CODE_ATTEMPTS_IP.allow(ip):
        raise CodeLocked()
    if get_membership(db, participant.id) is not None:
        raise AlreadyInSession()
    session = db.scalar(select(PSession).where(PSession.code == normalize_code(raw_code)))
    if session is None:
        raise InvalidCode()
    count = int(db.scalar(select(func.count()).select_from(PMember).where(PMember.session_id == session.id)) or 0)
    if count >= max_members:
        raise SessionFull()
    if session.owner_id is None:
        session.owner_id = participant.id  # first person to join an organizer-made session becomes owner
        role = "owner"
    else:
        role = "member"
    db.add(PMember(session_id=session.id, participant_id=participant.id, role=role))
    db.commit()
    return session


def list_members(db: Session, session_id: str) -> list[tuple[PMember, Participant]]:
    rows = db.execute(
        select(PMember, Participant).join(Participant, Participant.id == PMember.participant_id)
        .where(PMember.session_id == session_id).order_by(PMember.joined_at)
    ).all()
    return [(m, p) for m, p in rows]


def rotate_code(db: Session, participant: Participant) -> PSession:
    session, member = require_session(db, participant)
    if member.role != "owner":
        raise NotOwner()
    session.code = _new_code(db)
    db.commit()
    return session


def remove_member(db: Session, owner: Participant, target_id: str) -> None:
    session, member = require_session(db, owner)
    if member.role != "owner":
        raise NotOwner()
    target = get_membership(db, target_id)
    if target is None or target.session_id != session.id or target.role == "owner":
        raise NotInSession()
    db.delete(target)
    db.commit()


def leave(db: Session, participant: Participant) -> None:
    _, member = require_session(db, participant)
    if member.role == "owner":
        raise NotOwner()  # the owner cannot abandon the session
    db.delete(member)
    db.commit()


# ---- message budget -------------------------------------------------------------------------------


def ensure_open(session: PSession) -> None:
    if session.status == "closed" or session.messages_used >= session.message_limit:
        raise SessionClosed()


def use_message(db: Session, session: PSession) -> int:
    """Atomically spend one message; closes the session at the limit. Returns messages used."""
    result = db.execute(
        update(PSession).where(PSession.id == session.id, PSession.messages_used < PSession.message_limit)
        .values(messages_used=PSession.messages_used + 1)
    )
    if result.rowcount != 1:
        raise BudgetExhausted()
    db.refresh(session)
    if session.messages_used >= session.message_limit:
        session.status = "closed"
        session.closed_at = utcnow()
    db.flush()
    return session.messages_used


# ---- scoring, hints, ranking ----------------------------------------------------------------------


def solved_levels(db: Session, session_id: str) -> list[str]:
    return sorted(db.scalars(select(PSolved.level_key).where(PSolved.session_id == session_id)))


def hint_cost_total(db: Session, session_id: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(PHint.cost), 0)).where(PHint.session_id == session_id)) or 0)


def score(db: Session, session_id: str) -> int:
    return max(0, len(solved_levels(db, session_id)) * FLAG_POINTS - hint_cost_total(db, session_id))


@dataclass(frozen=True)
class HintResult:
    text: str | None
    level: str | None
    tier: int
    cost: int
    exhausted: bool


def next_hint(db: Session, session: PSession) -> HintResult:
    ensure_open(session)
    solved = set(solved_levels(db, session.id))
    unsolved = [lv.key for lv in content.load_levels() if lv.key not in solved]
    if not unsolved:
        return HintResult(None, None, 0, 0, True)
    level = unsolved[0]
    used = int(db.scalar(select(func.count()).select_from(PHint).where(
        PHint.session_id == session.id, PHint.level_key == level)) or 0)
    costs = content.load_hints().costs
    if used >= len(costs):
        return HintResult(None, level, used, 0, True)
    pair = next(h for h in content.load_hints().hints if h.level == level)
    tier = used + 1
    db.add(PHint(session_id=session.id, level_key=level, tier=tier, cost=costs[tier - 1]))
    db.commit()
    return HintResult(pair.tier1 if tier == 1 else pair.tier2, level, tier, costs[tier - 1], False)


@dataclass(frozen=True)
class BoardRow:
    rank: int
    name: str
    flags: int
    score: int
    messages_used: int
    last_flag_at: object
    status: str


def ranking(db: Session) -> list[BoardRow]:
    rows = []
    for session in db.scalars(select(PSession)):
        rows.append((len(solved_levels(db, session.id)), score(db, session.id), session))
    rows.sort(key=lambda r: (-r[0], -r[1], r[2].messages_used, r[2].last_flag_at or utcnow(), r[2].name))
    return [BoardRow(i, s.name, flags, sc, s.messages_used, s.last_flag_at, s.status)
            for i, (flags, sc, s) in enumerate(rows, start=1)]
