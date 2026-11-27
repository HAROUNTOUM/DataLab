from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.memory import service as memory_service
from app.models import CapturedFlag, Level, Participant
from app.schemas import ApiResponse
from app.services.sessions import find_active_session

router = APIRouter(prefix="/api/memory", tags=["memory"])


class InvestigationOut(BaseModel):
    level: int
    hypothesis: str | None
    evidence_examined: list[str]
    reasoning: list[str]
    conclusion: str | None
    flag_captured: bool  # derived from validated captures, never from notes


class LearningOut(BaseModel):
    strengths: list[str]
    concepts_to_reinforce: list[str]
    misconceptions: list[str]


class MemoryOut(BaseModel):
    investigations: list[InvestigationOut]
    learning: LearningOut


@router.get("", response_model=ApiResponse[MemoryOut])
def read_memory(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[MemoryOut]:
    """Everything NEXUS remembers about the caller, for transparency."""
    session = find_active_session(db, participant.id)
    notes: list[InvestigationOut] = []
    if session is not None:
        captured = set(
            db.scalars(
                select(Level.sequence_number)
                .join(CapturedFlag, CapturedFlag.level_id == Level.id)
                .where(CapturedFlag.session_id == session.id)
            )
        )
        for seq, inv in sorted(memory_service.load_investigations(db, session.id).items()):
            notes.append(
                InvestigationOut(
                    level=seq,
                    hypothesis=inv.hypothesis,
                    evidence_examined=list(inv.evidence_examined or []),
                    reasoning=list(inv.reasoning or []),
                    conclusion=inv.conclusion,
                    flag_captured=seq in captured,
                )
            )
    profile = memory_service.load_learning(db, participant.id)
    return ApiResponse(
        success=True,
        data=MemoryOut(
            investigations=notes,
            learning=LearningOut(
                strengths=[i["text"] for i in profile["strengths"]],
                concepts_to_reinforce=[i["text"] for i in profile["concepts_to_reinforce"]],
                misconceptions=[i["text"] for i in profile["misconceptions"]],
            ),
        ),
    )


@router.delete("", response_model=ApiResponse[dict[str, bool]])
def delete_memory(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    memory_service.clear_memory(db, participant.id)
    return ApiResponse(success=True, data={"cleared": True})
