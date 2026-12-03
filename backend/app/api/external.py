"""Read-only ranking for outside dashboards (for example the kaggle-leaderboard-aggregator). Needs an API key."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.proteus import apikeys, sessions as S
from app.proteus.models import PSession
from app.services.rate_limit import SlidingWindowLimiter

router = APIRouter(prefix="/api/external", tags=["external"])
KEY_LIMITER = SlidingWindowLimiter(max_events=120, window_seconds=60)
BAD_KEY_LIMITER = SlidingWindowLimiter(max_events=20, window_seconds=60)
COMPETITION = "PROTEUS"
TOTAL_LEVELS = 6


def require_api_key(request: Request, db: Session = Depends(get_db)):
    """`X-API-Key: <key>` or `Authorization: Bearer <key>`. Wrong keys are rate limited per address."""
    ip = request.client.host if request.client else "unknown"
    raw = request.headers.get("x-api-key") or ""
    if not raw:
        auth = request.headers.get("authorization", "")
        raw = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    row = apikeys.verify_key(db, raw)
    if row is None:
        if not BAD_KEY_LIMITER.allow(ip):
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    if not KEY_LIMITER.allow(str(row.id)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests")
    return row


@router.get("/leaderboard")
def leaderboard(format: str = Query(default="json", pattern="^(json|kaggle)$"), _key=Depends(require_api_key),
                db: Session = Depends(get_db)):
    """`format=json` (default): an object with the entries. `format=kaggle`: a bare list shaped like the rows the
    aggregator already reads from Kaggle (rank, teamId, teamName, submissionDate, score, all as strings)."""
    created = {s.name: s for s in db.query(PSession).all()}
    entries = []
    for r in S.ranking(db):
        session = created[r.name]
        when = r.last_flag_at or session.created_at
        entries.append({
            "rank": r.rank, "teamId": session.id, "teamName": r.name, "submissionDate": when.isoformat(),
            "score": r.score, "flags": r.flags, "flagsTotal": TOTAL_LEVELS, "messagesUsed": r.messages_used,
            "status": r.status,
        })
    if format == "kaggle":
        return [{"rank": e["rank"], "teamId": e["teamId"], "teamName": e["teamName"],
                 "submissionDate": e["submissionDate"], "score": str(e["score"])} for e in entries]
    return {"competition": COMPETITION, "entries": entries}
