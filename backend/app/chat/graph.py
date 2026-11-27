"""LangGraph wiring for one NEXUS turn.

Deterministic branches (flag, hint, progress, intro) never touch the LLM. Only
question/observation turns reach `nexus_response`, and every LLM reply passes `leak_guard`.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat import content, templates
from app.chat.context import HISTORY_LIMIT, StateView, build_messages
from app.chat.flag_reply import FLAG_PLACEHOLDER, compose_flag_reply, storable_user_text
from app.chat.guard import SAFE_REPLY, contains_flag_leak
from app.chat.hints import hints_used, reveal_next_hint
from app.chat.intents import classify_intent, extract_flag
from app.config import Settings
from app.llm.client import classify_exception
from app.llm.errors import LLMUnavailable
from app.memory import context as memory_context
from app.memory import extract as memory_extract
from app.memory import service as memory_service
from app.memory.schemas import CleanObservation
from app.models import AuditEvent, CapturedFlag, ChallengeSession, Conversation, Level, Participant
from app.services.errors import LevelNotFound, SessionInactive
from app.services.flag_service import SubmissionResult, submit_flag
from app.services.progression import FINAL_LEVEL_SEQUENCE
from app.services.sessions import RESTARTED, get_owned_session

logger = logging.getLogger(__name__)
Kind = Literal["nexus", "hint", "progress", "flag", "intro"]


class ChatModel(Protocol):
    def invoke(self, messages: list) -> Any: ...


class ChatState(TypedDict, total=False):
    message: str
    intent: str
    session: ChallengeSession
    level: Level
    history: list[tuple[str, str]]
    captured: dict[int, str]
    evidence: content.EvidenceBundle
    messages: list
    reply: str
    kind: Kind
    stored_user_text: str
    flag_result: SubmissionResult | None
    memory_block: str
    raw_observation: Any
    observation: CleanObservation | None


@dataclass(frozen=True)
class ChatDeps:
    db: Session
    participant: Participant
    session_id: str
    settings: Settings
    llm_provider: Callable[[], ChatModel]


def _levels(db: Session) -> list[Level]:
    return list(db.scalars(select(Level).where(Level.enabled.is_(True)).order_by(Level.sequence_number)))


def build_graph(deps: ChatDeps):
    db = deps.db

    def load_session(_: ChatState) -> ChatState:
        session = get_owned_session(db, participant_id=deps.participant.id, session_id=deps.session_id)
        if session.status == RESTARTED:
            raise SessionInactive(session.id)
        level = db.scalar(
            select(Level).where(
                Level.sequence_number == session.current_level, Level.challenge_id == session.challenge_id
            )
        )
        if level is None:
            raise LevelNotFound(session.current_level)
        rows = db.execute(
            select(Level.sequence_number, Level.title)
            .join(CapturedFlag, CapturedFlag.level_id == Level.id)
            .where(CapturedFlag.session_id == session.id, Level.is_final.is_(False))
        ).all()
        recent = db.scalars(
            select(Conversation)
            .where(Conversation.session_id == session.id)
            .order_by(Conversation.id.desc())
            .limit(HISTORY_LIMIT)
        ).all()
        return {
            "session": session,
            "level": level,
            "captured": {n: title for n, title in rows},
            "history": [(r.role, r.content) for r in reversed(recent)],
        }

    def classify(state: ChatState) -> ChatState:
        return {"intent": classify_intent(state["message"])}

    def route(state: ChatState) -> str:
        return {
            "submit_flag": "flag_flow",
            "request_hint": "hint_flow",
            "show_progress": "progress_flow",
            "start_level": "intro_flow",
        }.get(state["intent"], "retrieve_evidence")

    def flag_flow(state: ChatState) -> ChatState:
        session, level = state["session"], state["level"]
        flag = extract_flag(state["message"]) or ""
        result = submit_flag(
            db,
            participant_id=deps.participant.id,
            session_id=session.id,
            level_sequence=session.current_level,
            submitted=flag,
            pepper=deps.settings.flag_pepper,
        )
        reply = compose_flag_reply(db, session, level.sequence_number, result)
        # Reasoning around the flag is kept (flag hidden) so NEXUS can see it on later turns.
        stored = storable_user_text(db, state["message"], deps.settings.flag_pepper)
        return {"reply": reply, "kind": "flag", "flag_result": result, "stored_user_text": stored}

    def hint_flow(state: ChatState) -> ChatState:
        result = reveal_next_hint(db, state["session"], state["level"])
        reply = templates.EXHAUSTED_HINTS if result.exhausted else templates.hint_reply(result.number, result.text or "")
        return {"reply": reply, "kind": "hint"}

    def progress_flow(state: ChatState) -> ChatState:
        session = state["session"]
        levels = _levels(db)
        reply = templates.progress_reply(
            score=session.total_score,
            max_score=sum(lv.points for lv in levels),
            captured_titles=[t for _, t in sorted(state["captured"].items())],
            current_title=state["level"].title,
            status=session.status,
        )
        return {"reply": reply, "kind": "progress"}

    def intro_flow(state: ChatState) -> ChatState:
        return {"reply": content.level_entry(state["level"].sequence_number)["intro"], "kind": "intro"}

    def retrieve_evidence(state: ChatState) -> ChatState:
        bundle = content.retrieve_evidence(
            state["message"],
            current_level=state["level"].sequence_number,
            captured_levels=list(state["captured"]),
        )
        return {"evidence": bundle}

    def retrieve_memory(state: ChatState) -> ChatState:
        block = memory_context.render_memory_block(
            level=state["level"].sequence_number,
            investigations=memory_service.load_investigations(db, state["session"].id),
            captured=state["captured"],
            learning=memory_service.learning_view(memory_service.load_learning(db, deps.participant.id)),
        )
        return {"memory_block": block}

    def build_context(state: ChatState) -> ChatState:
        session, level = state["session"], state["level"]
        view = StateView(
            level_number=level.sequence_number,
            level_title=level.title,
            difficulty=level.difficulty,
            score=session.total_score,
            max_score=sum(lv.points for lv in _levels(db)),
            hints_used=hints_used(db, session, level),
            intent=state["intent"],
            captured=state["captured"],
        )
        return {
            "messages": build_messages(
                view=view, evidence=state["evidence"], history=state["history"], message=state["message"],
                memory_block=state.get("memory_block", ""),
            )
        }

    def nexus_response(state: ChatState) -> ChatState:
        llm = deps.llm_provider()  # LLMNotConfigured propagates untouched
        try:
            output = llm.invoke(state["messages"])
        except Exception as exc:  # noqa: BLE001 - only a coarse category is kept
            raise LLMUnavailable(classify_exception(exc)) from None
        return {"reply": str(output.content).strip(), "kind": "nexus"}

    def leak_guard(state: ChatState) -> ChatState:
        hashes = {lv.flag_hash for lv in _levels(db)}
        if not contains_flag_leak(state["reply"], hashes, deps.settings.flag_pepper):
            return {}
        db.add(
            AuditEvent(
                participant_id=deps.participant.id,
                session_id=state["session"].id,
                event_type="llm_flag_leak_blocked",
                event_data={"level": state["level"].sequence_number},
            )
        )
        return {"reply": SAFE_REPLY}

    def extract_memory(state: ChatState) -> ChatState:
        """Best-effort: a failed or malformed extraction must never fail the participant's turn."""
        if not deps.settings.memory_extraction_enabled:
            return {"raw_observation": None}
        try:
            raw = memory_extract.extract_raw(
                deps.llm_provider(),
                level_title=state["level"].title,
                message=state["message"],
                reply=state["reply"],
            )
        except Exception as exc:  # noqa: BLE001 - log the type only, never provider text
            logger.warning("memory extraction skipped: %s", type(exc).__name__)
            raw = None
        return {"raw_observation": raw}

    def validate_memory(state: ChatState) -> ChatState:
        return {"observation": memory_extract.validate_observation(state.get("raw_observation"))}

    def save_memory(state: ChatState) -> ChatState:
        observation = state.get("observation")
        if observation is not None:
            memory_service.save_observation(
                db, deps.participant.id, state["session"].id, state["level"].sequence_number, observation
            )
        return {}

    def save_turn(state: ChatState) -> ChatState:
        sid = state["session"].id
        db.add(Conversation(session_id=sid, role="user", content=state.get("stored_user_text") or state["message"]))
        db.add(Conversation(session_id=sid, role="assistant", content=state["reply"]))
        db.commit()
        return {}

    g = StateGraph(ChatState)
    for name, fn in [
        ("load_session", load_session), ("classify_intent", classify), ("flag_flow", flag_flow),
        ("hint_flow", hint_flow), ("progress_flow", progress_flow), ("intro_flow", intro_flow),
        ("retrieve_evidence", retrieve_evidence), ("retrieve_memory", retrieve_memory),
        ("build_context", build_context), ("extract_memory", extract_memory),
        ("validate_memory", validate_memory), ("save_memory", save_memory),
        ("nexus_response", nexus_response), ("leak_guard", leak_guard), ("save_turn", save_turn),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "load_session")
    g.add_edge("load_session", "classify_intent")
    g.add_conditional_edges(
        "classify_intent", route,
        {k: k for k in ("flag_flow", "hint_flow", "progress_flow", "intro_flow", "retrieve_evidence")},
    )
    for terminal in ("flag_flow", "hint_flow", "progress_flow", "intro_flow"):
        g.add_edge(terminal, "save_turn")
    g.add_edge("retrieve_evidence", "retrieve_memory")
    g.add_edge("retrieve_memory", "build_context")
    g.add_edge("build_context", "nexus_response")
    g.add_edge("nexus_response", "leak_guard")
    g.add_edge("leak_guard", "extract_memory")
    g.add_edge("extract_memory", "validate_memory")
    g.add_edge("validate_memory", "save_memory")
    g.add_edge("save_memory", "save_turn")
    g.add_edge("save_turn", END)
    return g.compile()
