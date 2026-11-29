"""Player API for the PROTEUS game: everything the one-page UI needs."""

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.config import Settings, get_settings
from app.models import AuditEvent, Participant
from app.proteus import content, engine as E, human, sessions as S
from app.proteus.errors import (
    AlreadyInSession, CodeLocked, InvalidCode, NameTaken, NotInSession, NotOwner, SessionFull,
)
from app.proteus.models import PMessage, PSession
from app.proteus.providers import ORDER, PROVIDERS, ensure_dev_keys, validate_key
from app.proteus.seed import reveal_flag
from app.proteus.threat import cooldown_remaining
from app.proteus.vault import vault
from app.schemas import ApiResponse, StrictModel
from app.services.rate_limit import SlidingWindowLimiter

router = APIRouter(prefix="/api/play", tags=["play"])
KEY_ATTEMPTS = SlidingWindowLimiter(max_events=5, window_seconds=600)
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
    key_mode: str
    providers: list[str]
    self_service: bool


class CreateIn(StrictModel):
    name: str = Field(min_length=2, max_length=60)


class JoinIn(StrictModel):
    code: str = Field(min_length=4, max_length=16)


class KeyIn(StrictModel):
    provider: str
    api_key: SecretStr

    @field_validator("provider")
    @classmethod
    def _known(cls, v: str) -> str:
        if v not in PROVIDERS:
            raise ValueError("unknown provider")
        return v

    @field_validator("api_key")
    @classmethod
    def _shape(cls, v: SecretStr) -> SecretStr:
        raw = v.get_secret_value()
        if not 8 <= len(raw) <= 512 or any(c.isspace() for c in raw):
            raise ValueError("invalid key format")
        return v


class HoldIn(StrictModel):
    nonce: str = Field(min_length=8, max_length=64)
    hold_ms: int = Field(ge=0, le=600_000)
    trusted: bool


class ChatIn(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
    telemetry: human.Telemetry | None = None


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


def _state(db: Session, participant: Participant, session: PSession, role: str, settings: Settings) -> dict:
    ensure_dev_keys(vault, session.id, settings)
    solved = S.solved_levels(db, session.id)
    members = [{"id": p.id, "name": p.display_name, "role": m.role} for m, p in S.list_members(db, session.id)]
    return {
        "name": session.name, "role": role, "status": session.status,
        "code": S.display_code(session.code) if role == "owner" else None,
        "members": members, "messages_used": session.messages_used, "message_limit": session.message_limit,
        "messages_left": max(0, session.message_limit - session.messages_used),
        "flags_found": len(solved), "flags_total": TOTAL_LEVELS, "score": S.score(db, session.id),
        "cooldown_seconds": cooldown_remaining(session),
        "key_mode": settings.key_mode, "keys": vault.state(session.id), "providers": list(ORDER),
        "hold_required": human.hold_required(db, participant.id),
    }


@router.get("/start", response_model=ApiResponse[StartOut])
def start(settings: Settings = Depends(get_settings)):
    return _ok(StartOut(story=content.render_story(settings.message_limit), greeting=content.load_greeting(),
                        message_limit=settings.message_limit, key_mode=settings.key_mode, providers=list(ORDER),
                        self_service=settings.self_service_sessions))


@router.get("/session")
def session_state(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)):
    session, role = _member(db, participant)
    return _ok(_state(db, participant, session, role, settings))


@router.post("/session", status_code=201)
def create_session(body: CreateIn, participant: Participant = Depends(get_current_participant),
                   db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    if not settings.self_service_sessions:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sessions are created by the organizers. Ask for your session code.")
    try:
        session = S.create_session(db, name=body.name, owner=participant, message_limit=settings.message_limit)
    except AlreadyInSession:
        raise HTTPException(status.HTTP_409_CONFLICT, "You are already in a session") from None
    except NameTaken:
        raise HTTPException(status.HTTP_409_CONFLICT, "That name is taken") from None
    return _ok(_state(db, participant, session, "owner", settings))


@router.post("/session/join")
def join(body: JoinIn, request: Request, participant: Participant = Depends(get_current_participant),
         db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    ip = request.client.host if request.client else "unknown"
    try:
        session = S.join_by_code(db, participant, body.code, ip=ip, max_members=settings.max_members)
    except CodeLocked:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Try again in a few minutes.") from None
    except InvalidCode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That code does not work.") from None
    except AlreadyInSession:
        raise HTTPException(status.HTTP_409_CONFLICT, "You are already in a session") from None
    except SessionFull:
        raise HTTPException(status.HTTP_409_CONFLICT, "That session is full") from None
    db.add(AuditEvent(participant_id=participant.id, event_type="p_session_joined", event_data={"session": session.id}))
    db.commit()
    session, role = _member(db, participant)
    return _ok(_state(db, participant, session, role, settings))


@router.post("/session/code/rotate")
def rotate(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
           settings: Settings = Depends(get_settings)):
    try:
        session = S.rotate_code(db, participant)
    except NotInSession:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not in a session") from None
    except NotOwner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the session owner can do that") from None
    db.add(AuditEvent(participant_id=participant.id, event_type="p_code_rotated", event_data={"session": session.id}))
    db.commit()
    return _ok(_state(db, participant, session, "owner", settings))


@router.delete("/session/members/{member_id}")
def remove_member(member_id: str, participant: Participant = Depends(get_current_participant),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        S.remove_member(db, participant, member_id)
    except NotOwner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the session owner can do that") from None
    except NotInSession:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found") from None
    session, role = _member(db, participant)
    return _ok(_state(db, participant, session, role, settings))


@router.post("/session/leave")
def leave(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db)):
    try:
        S.leave(db, participant)
    except NotInSession:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not in a session") from None
    except NotOwner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "The owner cannot leave the session") from None
    return _ok({"left": True})


@router.post("/keys")
def connect_key(body: KeyIn, participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
                settings: Settings = Depends(get_settings), transport=Depends(get_llm_transport)):
    session, _ = _member(db, participant)
    if settings.key_mode != "team_memory":
        raise HTTPException(status.HTTP_409_CONFLICT, "Keys are provided by the organizers in this mode.")
    if not KEY_ATTEMPTS.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many key attempts. Wait a few minutes.")
    check = validate_key(body.provider, body.api_key, transport=transport)
    if check.ok:
        vault.set(session.id, body.provider, body.api_key, check.model)
        db.add(AuditEvent(participant_id=participant.id, event_type="p_key_connected",
                          event_data={"session": session.id, "provider": body.provider}))  # provider only, never the value
        db.commit()
    return _ok({"provider": body.provider, "ok": check.ok, "category": check.category, "keys": vault.state(session.id)})


@router.delete("/keys/{provider}")
def disconnect_key(provider: str, participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db)):
    session, _ = _member(db, participant)
    vault.remove(session.id, provider)
    db.add(AuditEvent(participant_id=participant.id, event_type="p_key_removed", event_data={"session": session.id, "provider": provider}))
    db.commit()
    return _ok({"keys": vault.state(session.id)})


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
                                vault=vault, transport=transport)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Empty message") from None
    human.record_message(db, participant.id, session.id, body.text, body.telemetry, attack=out.kind in {"deflect", "warden"} and not out.counted)
    db.refresh(session)
    return _ok({"kind": out.kind, "reply": out.reply, "counted": out.counted, "new_flags": out.new_flags,
                "cooldown_seconds": out.cooldown_seconds, "state": _state(db, participant, session, "member", settings)})


@router.get("/messages")
def messages(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db)):
    session, _ = _member(db, participant)
    rows = db.scalars(select(PMessage).where(PMessage.session_id == session.id).order_by(PMessage.id.desc()).limit(200)).all()
    return _ok([{"id": m.id, "role": m.role, "sender": m.sender_name, "content": m.content,
                 "created_at": m.created_at.isoformat()} for m in reversed(rows)])


@router.post("/hint")
def hint(participant: Participant = Depends(get_current_participant), db: Session = Depends(get_db),
         settings: Settings = Depends(get_settings)):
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
