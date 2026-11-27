from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.chat.graph import ChatModel
from app.chat.intents import classify_intent
from app.chat.service import run_chat_turn
from app.config import Settings, get_settings
from app.llm.client import MESSAGES, build_chat_model
from app.llm.config import resolve_llm_config
from app.llm.errors import LLMNotConfigured, LLMUnavailable
from app.models import Conversation, Participant, Team
from app.schemas import ApiResponse, FlagSubmitOut
from app.schemas_chat import ChatOut, ChatRequest, MessageOut
from app.services.errors import SessionInactive, SessionNotFound
from app.services.rate_limit import CHAT_LIMITER, FLAG_SUBMIT_LIMITER
from app.services.sessions import get_owned_session

router = APIRouter(prefix="/api/chat", tags=["chat"])

HISTORY_PAGE = 100
_KEY_PROBLEMS = {"invalid_key", "quota_exceeded"}


def make_llm_provider(team: Team | None, settings: Settings) -> Callable[[], ChatModel]:
    """Lazy: the key is resolved and decrypted only when an LLM turn actually needs it."""

    def provider() -> ChatModel:
        return build_chat_model(resolve_llm_config(team, settings))

    return provider


def _llm_http_error(category: str) -> HTTPException:
    message = MESSAGES.get(category, MESSAGES["provider_unavailable"])
    if category in _KEY_PROBLEMS:
        return HTTPException(status.HTTP_409_CONFLICT, f"{message} Ask your team admin to check the API key.")
    if category == "rate_limited":
        return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, message)


@router.post("", response_model=ApiResponse[ChatOut])
def chat(
    body: ChatRequest,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[ChatOut]:
    if not CHAT_LIMITER.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many messages. Slow down, investigator.")
    if classify_intent(body.message) == "submit_flag" and not FLAG_SUBMIT_LIMITER.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many submissions")

    settings = get_settings()
    team = db.get(Team, participant.team_id) if participant.team_id is not None else None
    try:
        turn = run_chat_turn(
            db,
            participant=participant,
            session_id=body.session_id,
            message=body.message,
            settings=settings,
            llm_provider=make_llm_provider(team, settings),
        )
    except SessionNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found") from None
    except SessionInactive:
        raise HTTPException(status.HTTP_409_CONFLICT, "Session was restarted") from None
    except LLMNotConfigured:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Your team has not configured an API key. Ask your team admin to add one.",
        ) from None
    except LLMUnavailable as exc:
        raise _llm_http_error(exc.category) from None

    flag = turn.flag_result
    return ApiResponse(
        success=True,
        data=ChatOut(
            reply=turn.reply,
            kind=turn.kind,
            intent=turn.intent,
            flag_result=None
            if flag is None
            else FlagSubmitOut(
                status=flag.status,
                points_awarded=flag.points_awarded,
                total_score=flag.total_score,
                current_level=flag.current_level,
                session_status=flag.session_status,
            ),
        ),
    )


@router.get("/{session_id}/messages", response_model=ApiResponse[list[MessageOut]])
def history(
    session_id: str,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[list[MessageOut]]:
    try:
        session = get_owned_session(db, participant_id=participant.id, session_id=session_id)
    except SessionNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found") from None
    rows = db.scalars(
        select(Conversation)
        .where(Conversation.session_id == session.id)
        .order_by(Conversation.id.desc())
        .limit(HISTORY_PAGE)
    ).all()
    return ApiResponse(
        success=True,
        data=[MessageOut(role=r.role, content=r.content, created_at=r.created_at) for r in reversed(rows)],  # type: ignore[arg-type]
    )
