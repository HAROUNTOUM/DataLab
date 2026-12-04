"""Player API for the PROTEUS game: everything the one-page UI needs."""

from datetime import UTC

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.config import Settings, get_settings
from app.models import AuditEvent, Participant, utcnow
from app.proteus import content, engine as E, human, sessions as S
from app.proteus.errors import CodeLocked, InvalidCode, NotEnoughPoints, NotInSession, PurchaseLimit, SessionFull
from app.proteus.models import PMessage, PSession
from app.proteus.seed import reveal_flag
from app.proteus.threat import cooldown_remaining
from app.schemas import ApiResponse, StrictModel
from app.security import create_access_token
from app.services.rate_limit import SlidingWindowLimiter

router = APIRouter(prefix="/api/play", tags=["play"])
CHAT_GAP = SlidingWindowLimiter(max_events=1, window_seconds=2)  # two seconds between messages per participant
TOTAL_LEVELS = 6


def get_llm_transport() -> httpx.BaseTransport | None:
    return None  # tests override this to fake the providers


def _ok(data) -> ApiResponse:
    return ApiResponse(success=True, data=data)


class StartOut(BaseModel):
    story: str
    greeting: str
    message_limit: int


class EnterIn(StrictModel):
    code: str = Field(min_length=4, max_length=16)
    name: str = Field(min_length=2, max_length=40)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2 or not v.isprintable():
            raise ValueError("invalid name")
        return v


class HoldIn(StrictModel):
    nonce: str = Field(min_length=8, max_length=64)
    hold_ms: int = Field(ge=0, le=600_000)
    trusted: bool


NOT_ANSWERED = frozenset({"unavailable", "busy", "closed", "cooldown"})


class ChatIn(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
    telemetry: human.Telemetry | None = None


def _open(db: Session) -> None:
    """Organizers can close the challenge: no more messages, hints or purchases. Teams can still read their results."""
    if S.challenge_closed(db):
        raise HTTPException(status.HTTP_423_LOCKED, "The challenge is closed. Thank you for playing!")


def _member(db: Session, participant: Participant) -> tuple[PSession, str]:
    try:
        session, member = S.require_session(db, participant)
    except NotInSession:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not in a session") from None
    return session, member.role


def _flags(db: Session, session: PSession, settings: Settings) -> list[dict]:
    out = []
    for key in S.solved_levels(db, session.id):
        card = next(c for c in content.load_cards() if c.level == key)
        out.append({"level": key, "flag": reveal_flag(db, key, encryption_secret=settings.key_encryption_secret.get_secret_value()),
                    "card_title": card.title, "card_body": card.body})
    return out


def _timer(db: Session, session: PSession, solved_count: int) -> dict:
    """The team's clock runs from its first message to the sixth flag, or to the close, or to now. Server time only."""
    first = db.scalar(select(func.min(PMessage.created_at)).where(PMessage.session_id == session.id, PMessage.role == "user"))
    if first is None:
        return {"timer_started": False, "elapsed_seconds": 0, "timer_running": False}
    started = first if first.tzinfo else first.replace(tzinfo=UTC)
    stop = None
    if solved_count >= TOTAL_LEVELS and session.last_flag_at is not None:
        stop = session.last_flag_at
    elif session.closed_at is not None:
        stop = session.closed_at
    end = (stop if stop is None or stop.tzinfo else stop.replace(tzinfo=UTC)) or utcnow()
    return {"timer_started": True, "elapsed_seconds": max(0, int((end - started).total_seconds())), "timer_running": stop is None}


def _state(db: Session, participant: Participant, session: PSession, role: str, settings: Settings) -> dict:
    solved = S.solved_levels(db, session.id)
    members = [{"id": p.id, "name": p.display_name, "role": m.role} for m, p in S.list_members(db, session.id)]
    return {
        "name": session.name, "role": role, "status": session.status,
        "members": members, "messages_used": session.messages_used, "message_limit": session.message_limit,
        "messages_left": max(0, session.message_limit - session.messages_used),
        "flags_found": len(solved), "flags_total": TOTAL_LEVELS, "score": S.score(db, session.id),
        "cooldown_seconds": cooldown_remaining(session),
        "extra": {"size": settings.extra_messages, "cost": settings.extra_messages_cost,
                  "left": max(0, settings.extra_messages_max - S.purchase_count(db, session.id))},
        "challenge_closed": S.challenge_closed(db), "hint_costs": list(S.hint_costs()), "revealed": sorted(session.revealed or []), "solved": list(solved),
        **_timer(db, session, len(solved)),
        "hold_required": human.hold_required(db, participant.id),
    }


@router.get("/start", response_model=ApiResponse[StartOut])
def start(settings: Settings = Depends(get_settings)):
    return _ok(StartOut(story=content.render_story(settings.message_limit), greeting=content.load_greeting(),
                        message_limit=settings.message_limit))


@router.get("/session")
def session_state(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)):
    session, role = _member(db, participant)
    return _ok(_state(db, participant, session, role, settings))


@router.post("/enter")
def enter(body: EnterIn, request: Request, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Public. A team's session code and a display name are the whole login."""
    ip = request.client.host if request.client else "unknown"
    try:
        session, player = S.enter_by_code(db, body.code, body.name, ip=ip, max_members=settings.max_members)
    except CodeLocked:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many wrong codes. Try again in a few minutes.") from None
    except InvalidCode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That code does not work.") from None
    except SessionFull:
        raise HTTPException(status.HTTP_409_CONFLICT, "That team is full.") from None
    db.add(AuditEvent(participant_id=player.id, event_type="p_entered", event_data={"session": session.id}))
    db.commit()
    return _ok({"access_token": create_access_token(player.id), "token_type": "bearer"})


@router.get("/hold")
def get_hold(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db)):
    hold = human.issue_hold(db, participant.id)
    return _ok({"nonce": hold.nonce, "seconds": human.HOLD_SECONDS})


@router.post("/hold")
def post_hold(body: HoldIn, participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db)):
    ok = human.verify_hold(db, participant.id, body.nonce, body.hold_ms, body.trusted)
    return _ok({"ok": ok})


@router.post("/chat")
def chat(body: ChatIn, participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
         settings: Settings = Depends(get_settings), transport=Depends(get_llm_transport)):
    _open(db)
    session, _ = _member(db, participant)
    if not CHAT_GAP.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Slow down.")
    if human.hold_required(db, participant.id):
        raise HTTPException(status.HTTP_428_PRECONDITION_REQUIRED, "hold_required")
    wait = human.slow_mode_wait(db, participant.id, session.id)
    if wait:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Slow mode: wait {wait} seconds.")
    try:
        out = E.process_message(db, session=session, participant=participant, raw_text=body.text, settings=settings,
                                transport=transport)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Empty message") from None
    # A message that Yani never answered (model down, closed, cooldown, busy) is not a human check: it must not bring the hold closer,
    # or a team retrying through an outage would be asked to hold after two tries.
    if out.kind not in NOT_ANSWERED:
        human.record_message(db, participant.id, session.id, body.text, body.telemetry, attack=out.kind in {"deflect", "warden"} and not out.counted)
    db.refresh(session)
    return _ok({"kind": out.kind, "reply": out.reply, "counted": out.counted, "new_flags": out.new_flags,
                "cooldown_seconds": out.cooldown_seconds, "state": _state(db, participant, session, "member", settings)})


@router.post("/messages/buy")
def buy_messages(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)):
    """Extra messages for points (EXTRA_MESSAGES, EXTRA_MESSAGES_COST, EXTRA_MESSAGES_MAX)."""
    _open(db)
    session, role = _member(db, participant)
    try:
        S.buy_messages(db, session, participant, size=settings.extra_messages, cost=settings.extra_messages_cost,
                       max_purchases=settings.extra_messages_max)
    except PurchaseLimit:
        raise HTTPException(status.HTTP_409_CONFLICT, "Your team has bought all the extra messages it can.") from None
    except NotEnoughPoints:
        raise HTTPException(status.HTTP_409_CONFLICT, f"You need at least {settings.extra_messages_cost} points to buy messages.") from None
    db.add(AuditEvent(participant_id=participant.id, event_type="p_messages_bought", event_data={"session": session.id}))
    db.commit()
    return _ok(_state(db, participant, session, role, settings))


@router.get("/messages")
def messages(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db)):
    session, _ = _member(db, participant)
    rows = db.scalars(select(PMessage).where(PMessage.session_id == session.id).order_by(PMessage.id.desc()).limit(200)).all()
    return _ok([{"id": m.id, "role": m.role, "sender": m.sender_name, "content": m.content,
                 "created_at": m.created_at.isoformat()} for m in reversed(rows)])


@router.post("/hint")
def hint(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
         settings: Settings = Depends(get_settings)):
    _open(db)
    session, _ = _member(db, participant)
    try:
        res = S.next_hint(db, session)
    except Exception:  # noqa: BLE001 - closed session
        raise HTTPException(status.HTTP_409_CONFLICT, "The session is closed") from None
    if res.text:
        db.add(PMessage(session_id=session.id, role="system", sender_id=participant.id, sender_name=participant.display_name,
                        content=f"Hint (-{res.cost}): {res.text}"))
        db.commit()
    return _ok({"text": res.text, "cost": res.cost, "tier": res.tier, "exhausted": res.exhausted, "score": S.score(db, session.id)})


@router.get("/flags")
def flags(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
          settings: Settings = Depends(get_settings)):
    session, _ = _member(db, participant)
    return _ok(_flags(db, session, settings))
