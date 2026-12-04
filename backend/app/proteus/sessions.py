"""Team sessions: creation, session codes, membership, message budget, scoring, hints, ranking."""

import secrets
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Participant, utcnow
from app.proteus import content
from app.proteus.errors import (
    BudgetExhausted,
    CodeLocked,
    InvalidCode,
    NameTaken,
    NotEnoughPoints,
    PurchaseLimit,
    NotInSession,
    SessionClosed,
    SessionFull,
)
from app.proteus.models import PHint, PMember, PPurchase, PSession, PSetting, PSolved
from app.services.rate_limit import SlidingWindowLimiter

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
CODE_LENGTH = 8
FLAG_POINTS = 100
CODE_FAILS_IP = SlidingWindowLimiter(max_events=10, window_seconds=600)  # wrong codes per address; good entries never count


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


def create_session(db: Session, *, name: str, message_limit: int = 30) -> PSession:
    """Teams are made by organizers only. Players never create sessions."""
    session = PSession(name=name.strip(), code=_new_code(db), message_limit=message_limit)
    db.add(session)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise NameTaken(name) from None
    db.commit()
    return session


def bulk_create(db: Session, *, count: int, prefix: str = "Team", message_limit: int = 30) -> list[PSession]:
    existing = int(db.scalar(select(func.count()).select_from(PSession)) or 0)
    created = []
    for i in range(1, count + 1):
        created.append(create_session(db, name=f"{prefix} {existing + i:02d}", message_limit=message_limit))
    return created


def get_membership(db: Session, participant_id: str) -> PMember | None:
    return db.scalar(select(PMember).where(PMember.participant_id == participant_id))


def require_session(db: Session, participant: Participant) -> tuple[PSession, PMember]:
    member = get_membership(db, participant.id)
    session = db.get(PSession, member.session_id) if member else None
    if member is None or session is None:
        raise NotInSession()
    return session, member


def _player_for(db: Session, session: PSession, display_name: str) -> Participant | None:
    """The teammate who already uses this name in the session (coming back on another device)."""
    wanted = display_name.strip().casefold()
    for _, participant in list_members(db, session.id):
        if participant.display_name.strip().casefold() == wanted:
            return participant
    return None


def enter_by_code(db: Session, raw_code: str, display_name: str, *, ip: str, max_members: int) -> tuple[PSession, Participant]:
    """The only way into the game: a team's session code plus a display name. No account, no password.

    A name already used in the team returns that teammate (a refresh or a second device); a new name adds a
    teammate while the team has room. Only wrong codes are rate limited per address, so a whole room behind one network can enter."""
    if CODE_FAILS_IP.blocked(ip):
        raise CodeLocked()
    session = db.scalar(select(PSession).where(PSession.code == normalize_code(raw_code)))
    if session is None:
        CODE_FAILS_IP.allow(ip)
        raise InvalidCode()
    returning = _player_for(db, session, display_name)
    if returning is not None:
        return session, returning
    count = int(db.scalar(select(func.count()).select_from(PMember).where(PMember.session_id == session.id)) or 0)
    if count >= max_members:
        raise SessionFull()
    player = Participant(email=f"player-{secrets.token_hex(8)}@players.invalid", display_name=display_name.strip(),
                         password_hash="!", role="player")  # "!" never verifies: a player has no password
    db.add(player)
    db.flush()
    db.add(PMember(session_id=session.id, participant_id=player.id, role="member"))
    db.commit()
    return session, player


def list_members(db: Session, session_id: str) -> list[tuple[PMember, Participant]]:
    rows = db.execute(
        select(PMember, Participant).join(Participant, Participant.id == PMember.participant_id)
        .where(PMember.session_id == session_id).order_by(PMember.joined_at)
    ).all()
    return [(m, p) for m, p in rows]


def rotate_code(db: Session, session: PSession) -> PSession:
    """Organizer action: the old code stops working at once."""
    session.code = _new_code(db)
    db.commit()
    return session


def remove_member(db: Session, session: PSession, participant_id: str) -> None:
    member = get_membership(db, participant_id)
    if member is None or member.session_id != session.id:
        raise NotInSession()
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


def hint_costs() -> tuple[int, int]:
    """Points for the first and second hint, from HINT_COSTS. Read when used, so a change applies to every team at once."""
    a, b = get_settings().hint_costs.split(",")
    return int(a), int(b)


def hint_cost_total(db: Session, session_id: str) -> int:
    costs = hint_costs()
    tiers = db.scalars(select(PHint.tier).where(PHint.session_id == session_id)).all()
    return sum(costs[t - 1] for t in tiers if 1 <= t <= len(costs))


def purchase_cost_total(db: Session, session_id: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(PPurchase.cost), 0)).where(PPurchase.session_id == session_id)) or 0)


def purchase_count(db: Session, session_id: str) -> int:
    return int(db.scalar(select(func.count()).select_from(PPurchase).where(PPurchase.session_id == session_id)) or 0)


def earned_points(db: Session, session_id: str) -> int:
    """Points from flags, minus hints and purchases, before any organizer adjustment."""
    return len(solved_levels(db, session_id)) * FLAG_POINTS - hint_cost_total(db, session_id) - purchase_cost_total(db, session_id)


def score(db: Session, session_id: str) -> int:
    adjust = db.scalar(select(PSession.score_adjust).where(PSession.id == session_id)) or 0
    return max(0, earned_points(db, session_id) + adjust)


def set_score(db: Session, session: PSession, target: int) -> int:
    """Organizer sets the team's score to `target`: the difference is kept as an adjustment, so later flags still count."""
    session.score_adjust = target - earned_points(db, session.id)
    db.commit()
    return score(db, session.id)


def buy_messages(db: Session, session: PSession, participant: Participant | None, *, size: int, cost: int, max_purchases: int) -> PSession:
    """Spend points for more messages. Needs the points in hand (a score of 0 cannot buy), and a team can buy only so often.
    A team that ran out of messages is open again."""
    if purchase_count(db, session.id) >= max_purchases:
        raise PurchaseLimit()
    if score(db, session.id) < cost:
        raise NotEnoughPoints()
    db.execute(update(PSession).where(PSession.id == session.id).values(message_limit=PSession.message_limit + size))
    db.add(PPurchase(session_id=session.id, participant_id=participant.id if participant else None, messages=size, cost=cost))
    db.flush()
    db.refresh(session)
    if session.status == "closed" and session.messages_used < session.message_limit:
        session.status, session.closed_at = "active", None
    db.commit()
    return session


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
    costs = hint_costs()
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


CLOSED_KEY = "challenge_closed"


def challenge_closed(db: Session) -> bool:
    return (db.scalar(select(PSetting.value).where(PSetting.key == CLOSED_KEY)) or "") == "1"


def set_challenge_closed(db: Session, closed: bool) -> None:
    row = db.get(PSetting, CLOSED_KEY) or PSetting(key=CLOSED_KEY)
    row.value = "1" if closed else ""
    db.add(row)
    db.commit()
