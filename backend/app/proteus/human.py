"""AI-player detection: a press-and-hold check and a suspicion score. Soft actions only; never bans or edits scores."""

import secrets
import statistics
from datetime import timedelta

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import utcnow
from app.proteus.models import PHold, PMessage, PSuspicion
from app.proteus.threat import aware

HOLD_SECONDS = 2.0
HOLD_EXPIRES = timedelta(minutes=10)  # a dialog left open for a while must still work; the nonce stays single-use
HOLD_EVERY = 10  # messages between checks
HOLD_FIRST_AFTER = 2  # a new player sends the first messages freely, so the warm-up flag is never blocked; the first check comes after them
CHALLENGE_AT = 40.0
SLOW_AT = 70.0
SLOW_GAP_SECONDS = 10
AFTER_HOLD_SCORE = 20.0  # below both the challenge (40) and slow-mode (70) lines
AGENT_CANARY = "KESTREL-4417"  # planted in invisible page text aimed at browsing agents


class Telemetry(BaseModel):
    """Client-reported, untrusted, bounded. Counts only, never keystroke contents."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    keystrokes: int = Field(default=0, ge=0, le=5000)
    chars: int = Field(default=0, ge=0, le=5000)
    pastes: int = Field(default=0, ge=0, le=200)  # paste attempts (the page blocks them)
    copies: int = Field(default=0, ge=0, le=200)  # copy, cut and context-menu attempts on the conversation
    blurs: int = Field(default=0, ge=0, le=500)  # times the tab lost focus since the last message
    typing_ms: int = Field(default=0, ge=0, le=3_600_000)
    webdriver: bool = False
    trusted_events: int = Field(default=0, ge=0, le=100000)
    pointer_moves: int = Field(default=0, ge=0, le=1_000_000)


class Signal(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    weight: float


class SuspicionAssessment(BaseModel):
    model_config = ConfigDict(frozen=True)

    score: float
    signals: tuple[Signal, ...]
    challenge: bool
    slow: bool


def _row(db: Session, participant_id: str) -> PSuspicion:
    row = db.get(PSuspicion, participant_id)
    if row is None:
        row = PSuspicion(participant_id=participant_id, score=0.0, signals=[], messages_since_hold=0)
        db.add(row)
        db.flush()
    return row


def issue_hold(db: Session, participant_id: str, now=None) -> PHold:
    hold = PHold(nonce=secrets.token_hex(16), participant_id=participant_id, issued_at=now or utcnow())
    db.add(hold)
    db.commit()
    return hold


def verify_hold(db: Session, participant_id: str, nonce: str, hold_ms: int, trusted: bool, now=None) -> bool:
    """Server clock decides: at least 2 s between issue and completion, single use, bound to the participant."""
    now = now or utcnow()
    hold = db.get(PHold, nonce)
    if hold is None or hold.participant_id != participant_id or hold.used:
        return False
    hold.used = True
    issued = aware(hold.issued_at)
    elapsed = (now - issued).total_seconds()
    ok = HOLD_SECONDS <= elapsed <= HOLD_EXPIRES.total_seconds() and hold_ms >= HOLD_SECONDS * 1000 - 100 and trusted
    if ok:
        row = _row(db, participant_id)
        row.messages_since_hold = 0
        row.last_hold_at = now
        # Passing the check is the answer to the doubt: without this, a score above the challenge line would ask for the
        # same hold before every message. Weak signals pile up again if the behaviour continues.
        row.score = min(row.score, AFTER_HOLD_SCORE)
        row.updated_at = now
    db.commit()
    return ok


def assess(db: Session, participant_id: str, now=None) -> SuspicionAssessment:
    row = _row(db, participant_id)
    now = now or utcnow()
    score = _decayed(row, now)
    return SuspicionAssessment(score=score, signals=tuple(Signal(**s) for s in (row.signals or [])[-10:]),
                               challenge=score >= CHALLENGE_AT, slow=score >= SLOW_AT)


def _decayed(row: PSuspicion, now) -> float:
    if row.updated_at is None:
        return row.score
    minutes = max(0.0, (now - aware(row.updated_at)).total_seconds() / 60)
    return max(0.0, row.score - minutes)  # one point per minute


def hold_required(db: Session, participant_id: str, now=None) -> bool:
    row = _row(db, participant_id)
    if row.allowlisted:
        return False
    first_check_due = row.last_hold_at is None and row.messages_since_hold >= HOLD_FIRST_AFTER
    return first_check_due or row.messages_since_hold >= HOLD_EVERY or assess(db, participant_id, now).challenge


def slow_mode_wait(db: Session, participant_id: str, session_id: str, now=None) -> int:
    """Seconds the participant must still wait under slow mode (0 when not applicable)."""
    if _row(db, participant_id).allowlisted or not assess(db, participant_id, now).slow:
        return 0
    now = now or utcnow()
    last = db.scalar(select(PMessage.created_at).where(PMessage.session_id == session_id, PMessage.sender_id == participant_id)
                     .order_by(PMessage.id.desc()).limit(1))
    if last is None:
        return 0
    return max(0, SLOW_GAP_SECONDS - int((now - aware(last)).total_seconds()))


def record_message(
    db: Session, participant_id: str, session_id: str, text: str, telemetry: Telemetry | None, *,
    attack: bool = False, now=None,
) -> SuspicionAssessment:
    """Update the score from server-side timing first, then weak client signals. Counts one message toward the next hold."""
    now = now or utcnow()
    row = _row(db, participant_id)
    if row.allowlisted:
        return assess(db, participant_id, now)
    signals: list[Signal] = []
    last_reply = db.scalar(select(PMessage.created_at).where(PMessage.session_id == session_id, PMessage.role == "assistant")
                           .order_by(PMessage.id.desc()).limit(1))
    if last_reply is not None and (now - aware(last_reply)).total_seconds() < 1.5:
        signals.append(Signal(name="machine_speed", weight=10))
    stamps = [aware(t) for t in db.scalars(select(PMessage.created_at).where(
        PMessage.sender_id == participant_id, PMessage.role == "user").order_by(PMessage.id.desc()).limit(6))]
    if len(stamps) >= 5:
        gaps = [(a - b).total_seconds() for a, b in zip(stamps, stamps[1:])]
        if statistics.pstdev(gaps) < 0.4:
            signals.append(Signal(name="regular_cadence", weight=15))
    if AGENT_CANARY.lower() in text.lower():
        signals.append(Signal(name="agent_canary", weight=60))
    if attack:
        signals.append(Signal(name="attack_attempt", weight=10))
    if telemetry is not None:
        if telemetry.webdriver:
            signals.append(Signal(name="webdriver", weight=20))
        if telemetry.pastes >= 1:
            signals.append(Signal(name="paste_attempt", weight=min(8, 4 * telemetry.pastes)))
        if telemetry.copies >= 1:
            signals.append(Signal(name="copy_attempt", weight=min(6, 3 * telemetry.copies)))
        if telemetry.blurs >= 4:  # looking something up in another tab is normal; only a lot of it counts
            signals.append(Signal(name="tab_switching", weight=min(6, 2 * telemetry.blurs)))
        if telemetry.chars > 40 and telemetry.keystrokes == 0 and telemetry.pastes == 0:
            signals.append(Signal(name="no_typing", weight=10))
        if telemetry.trusted_events == 0:
            signals.append(Signal(name="scripted_events", weight=10))
        elif telemetry.pointer_moves == 0:
            signals.append(Signal(name="no_pointer", weight=5))
    base = _decayed(row, now)
    row.score = min(100.0, base + sum(s.weight for s in signals))
    row.signals = [*(row.signals or []), *[s.model_dump() for s in signals]][-20:]
    row.messages_since_hold += 1
    row.updated_at = now
    db.commit()
    return assess(db, participant_id, now)
