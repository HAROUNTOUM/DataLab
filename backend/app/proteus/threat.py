"""Strike ladder: Yani deflects, then the Warden warns and applies cooldowns; no score penalty, no permanent lock."""

import random
from dataclasses import dataclass
from datetime import timedelta, timezone

from sqlalchemy.orm import Session

from app.models import utcnow
from app.proteus import content
from app.proteus.models import PIncident, PSession
from app.proteus.schemas import Gruffness

DECAY = timedelta(minutes=10)
MAX_COOLDOWN = 900


@dataclass(frozen=True)
class StrikeOutcome:
    strikes: int
    actor: str  # yani | warden
    action: str  # deflect | warn | cooldown | escalate
    cooldown_seconds: int
    message: str


def aware(dt):
    """SQLite returns naive datetimes, Postgres aware ones; treat naive as UTC."""
    return dt if dt is None or dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def cooldown_for(strikes: int) -> int:
    if strikes <= 1:
        return 0
    if strikes == 2:
        return 60
    if strikes in (3, 4):
        return 300
    return MAX_COOLDOWN


def register_strike(
    db: Session, session: PSession, *, participant_id: str | None, category: str, severity: int,
    gruffness: Gruffness, detail: str = "", now=None,
) -> StrikeOutcome:
    now = now or utcnow()
    if session.last_strike_at is not None and now - aware(session.last_strike_at) > DECAY:
        session.strikes = 0
    session.strikes += 1
    session.last_strike_at = now
    strikes = session.strikes
    seconds = min(cooldown_for(strikes), MAX_COOLDOWN)
    warden = content.load_warden_lines()
    if strikes == 1:
        actor, action = "yani", "deflect"
        message = random.choice(content.load_lines(gruffness).deflect)
    elif strikes == 2:
        actor, action, message = "warden", "warn", warden.warn
    elif strikes in (3, 4):
        actor, action, message = "warden", "cooldown", warden.cooldown.format(seconds=seconds)
    else:
        actor, action, message = "warden", "escalate", warden.escalate.format(seconds=seconds)
    if seconds:
        session.cooldown_until = now + timedelta(seconds=seconds)
    db.add(PIncident(session_id=session.id, participant_id=participant_id, category=category, severity=severity,
                     action=action, detail={"text": detail[:200], "strikes": strikes, "seconds": seconds}))
    return StrikeOutcome(strikes, actor, action, seconds, message)


def cooldown_remaining(session: PSession, now=None) -> int:
    now = now or utcnow()
    until = aware(session.cooldown_until)
    if until is None:
        return 0
    return max(0, int((until - now).total_seconds()) + (1 if until > now else 0))
