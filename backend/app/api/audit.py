from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.chat import _llm_http_error
from app.api.deps import get_current_participant, get_db
from app.audit.coverage import ALL_LEVELS
from app.audit.service import submit_final_audit
from app.config import Settings, get_settings
from app.llm.client import build_chat_model
from app.llm.config import resolve_llm_config
from app.llm.errors import LLMNotConfigured, LLMUnavailable
from app.models import AuditRubric, FinalAuditSubmission, Participant, Team
from app.schemas import ApiResponse
from app.schemas_audit import AuditRequest, AuditResultOut, CriterionOut, SubmissionSummaryOut
from app.services.errors import (
    AuditAlreadyAccepted,
    AuditAttemptsExhausted,
    AuditNotAvailable,
    SessionInactive,
    SessionNotFound,
)
from app.services.rate_limit import AUDIT_LIMITER
from app.services.sessions import get_owned_session

router = APIRouter(prefix="/api/final-audit", tags=["final-audit"])

# The free model is a reasoning model: a thorough audit needs ~2-3k thinking tokens before the answer.
ASSESSMENT_MAX_TOKENS = 4000
ASSESSMENT_TIMEOUT_SECONDS = 150.0


def make_audit_llm_provider(team: Team | None, settings: Settings) -> Callable:
    def provider():
        return build_chat_model(
            resolve_llm_config(team, settings),
            max_tokens=ASSESSMENT_MAX_TOKENS,
            timeout=ASSESSMENT_TIMEOUT_SECONDS,
        )

    return provider


@router.post("/submit", response_model=ApiResponse[AuditResultOut])
def submit(
    body: AuditRequest,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[AuditResultOut]:
    if not AUDIT_LIMITER.allow(participant.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many audit submissions. Wait a few minutes.")
    settings = get_settings()
    team = db.get(Team, participant.team_id) if participant.team_id is not None else None
    try:
        result = submit_final_audit(
            db,
            participant=participant,
            session_id=body.session_id,
            text=body.audit,
            llm_provider=make_audit_llm_provider(team, settings),
            settings=settings,
        )
    except SessionNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found") from None
    except SessionInactive:
        raise HTTPException(status.HTTP_409_CONFLICT, "Session was restarted") from None
    except AuditNotAvailable:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Capture all nine flags before the final audit") from None
    except AuditAlreadyAccepted:
        raise HTTPException(status.HTTP_409_CONFLICT, "The final audit is already accepted") from None
    except AuditAttemptsExhausted:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "No attempts remain. Ask an administrator to review your audit."
        ) from None
    except LLMNotConfigured:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Your team has not configured an API key. Ask your team admin to add one.",
        ) from None
    except LLMUnavailable as exc:
        raise _llm_http_error(exc.category) from None
    return ApiResponse(
        success=True,
        data=AuditResultOut(
            submission_id=result.submission_id,
            status=result.status,  # type: ignore[arg-type]
            criteria=[CriterionOut(**c) for c in result.criteria],
            missing_levels=result.missing_levels,
            points_awarded=result.points_awarded,
            total_score=result.total_score,
            attempts_remaining=result.attempts_remaining,
        ),
    )


@router.get("/{session_id}/submissions", response_model=ApiResponse[list[SubmissionSummaryOut]])
def submissions(
    session_id: str,
    participant: Participant = Depends(get_current_participant),
    db: Session = Depends(get_db),
) -> ApiResponse[list[SubmissionSummaryOut]]:
    """Own history only: statuses and feedback, never the audit text."""
    try:
        session = get_owned_session(db, participant_id=participant.id, session_id=session_id)
    except SessionNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found") from None
    rows = db.scalars(
        select(FinalAuditSubmission)
        .where(FinalAuditSubmission.session_id == session.id, FinalAuditSubmission.status != "assessment_failed")
        .order_by(FinalAuditSubmission.created_at.desc())
    ).all()
    titles = {}
    rubric = db.scalar(select(AuditRubric).where(AuditRubric.is_active.is_(True)))
    if rubric:
        titles = {c["id"]: c["title"] for c in rubric.criteria}
    return ApiResponse(
        success=True,
        data=[
            SubmissionSummaryOut(
                id=r.id,
                status=r.status,
                created_at=r.created_at,
                criteria=[
                    CriterionOut(id=c["id"], title=titles.get(c["id"], c["id"]), passed=c["passed"], comment=c["comment"])
                    for c in (r.assessment or {}).get("criteria", [])
                ],
                missing_levels=sorted(ALL_LEVELS - set(r.coverage or [])),
            )
            for r in rows
        ],
    )
