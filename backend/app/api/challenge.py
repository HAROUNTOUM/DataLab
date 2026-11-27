from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_participant, get_db
from app.models import CapturedFlag, ChallengeSession, Level, Participant
from app.schemas import ApiResponse, LeaderboardRow, LevelOut, ProgressOut
from app.services.progression import FINAL_LEVEL_SEQUENCE, is_unlocked
from app.services.sessions import RESTARTED, find_active_session

router = APIRouter(prefix="/api", tags=["challenge"])

LEADERBOARD_SIZE = 50


def _captured_levels(db: Session, session: ChallengeSession) -> list[int]:
    rows = db.scalars(
        select(Level.sequence_number)
        .join(CapturedFlag, CapturedFlag.level_id == Level.id)
        .where(CapturedFlag.session_id == session.id)
        .order_by(Level.sequence_number)
    )
    return list(rows)


@router.get("/challenge/levels", response_model=ApiResponse[list[LevelOut]])
def list_levels(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[list[LevelOut]]:
    session = find_active_session(db, participant.id)
    captured = set(_captured_levels(db, session)) if session else set()
    levels = db.scalars(
        select(Level).where(Level.enabled.is_(True)).order_by(Level.sequence_number)
    ).all()

    def state(level: Level) -> str:
        if level.sequence_number in captured:
            return "captured"
        if session is not None:
            return "unlocked" if is_unlocked(session, level) else "locked"
        return "unlocked" if level.sequence_number == 1 else "locked"

    return ApiResponse(
        success=True,
        data=[
            LevelOut(
                sequence_number=lv.sequence_number,
                title=lv.title,
                difficulty=lv.difficulty,
                description=lv.description,
                points=lv.points,
                is_final=lv.is_final,
                status=state(lv),  # type: ignore[arg-type]
            )
            for lv in levels
        ],
    )


@router.get("/progress", response_model=ApiResponse[ProgressOut])
def progress(
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[ProgressOut]:
    session = find_active_session(db, participant.id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active session")
    max_score = sum(db.scalars(select(Level.points).where(Level.enabled.is_(True))))
    return ApiResponse(
        success=True,
        data=ProgressOut(
            session_id=session.id,
            current_level=session.current_level,
            total_score=session.total_score,
            max_score=max_score,
            status=session.status,
            captured_levels=_captured_levels(db, session),
            final_audit_available=session.current_level >= FINAL_LEVEL_SEQUENCE
            and not session.final_audit_accepted,
        ),
    )


@router.get("/leaderboard", response_model=ApiResponse[list[LeaderboardRow]])
def leaderboard(
    _: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[list[LeaderboardRow]]:
    rows = db.execute(
        select(Participant.display_name, ChallengeSession.total_score)
        .join(ChallengeSession, ChallengeSession.participant_id == Participant.id)
        .where(ChallengeSession.status != RESTARTED)
        .order_by(ChallengeSession.total_score.desc(), ChallengeSession.last_activity_at.asc())
        .limit(LEADERBOARD_SIZE)
    ).all()
    return ApiResponse(
        success=True,
        data=[
            LeaderboardRow(rank=i, display_name=name, total_score=score)
            for i, (name, score) in enumerate(rows, start=1)
        ],
    )
