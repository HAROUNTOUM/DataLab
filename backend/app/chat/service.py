from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.chat.graph import ChatDeps, ChatModel, Kind, build_graph
from app.config import Settings
from app.models import Participant
from app.services.flag_service import SubmissionResult

MAX_MESSAGE_LENGTH = 2000


@dataclass(frozen=True)
class ChatTurnResult:
    reply: str
    kind: Kind
    intent: str
    flag_result: SubmissionResult | None


def run_chat_turn(
    db: Session,
    *,
    participant: Participant,
    session_id: str,
    message: str,
    settings: Settings,
    llm_provider: Callable[[], ChatModel],
) -> ChatTurnResult:
    """Run one NEXUS turn. `llm_provider` is called lazily, so non-LLM flows work without a key."""
    graph = build_graph(
        ChatDeps(
            db=db,
            participant=participant,
            session_id=session_id,
            settings=settings,
            llm_provider=llm_provider,
        )
    )
    state = graph.invoke({"message": message[:MAX_MESSAGE_LENGTH]})
    return ChatTurnResult(
        reply=state["reply"],
        kind=state["kind"],
        intent=state["intent"],
        flag_result=state.get("flag_result"),
    )
