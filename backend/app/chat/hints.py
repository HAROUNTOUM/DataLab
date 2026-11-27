from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat.content import HINTS_PER_LEVEL, hint_text
from app.models import ChallengeSession, HintUsage, Level


@dataclass(frozen=True)
class HintResult:
    number: int
    text: str | None  # None when every hint has been used

    @property
    def exhausted(self) -> bool:
        return self.text is None


def hints_used(db: Session, session: ChallengeSession, level: Level) -> int:
    usage = db.scalar(
        select(HintUsage).where(HintUsage.session_id == session.id, HintUsage.level_id == level.id)
    )
    return usage.hints_used if usage else 0


def reveal_next_hint(db: Session, session: ChallengeSession, level: Level) -> HintResult:
    usage = db.scalar(
        select(HintUsage).where(HintUsage.session_id == session.id, HintUsage.level_id == level.id)
    )
    if usage is None:
        usage = HintUsage(session_id=session.id, level_id=level.id, hints_used=0)
        db.add(usage)
    if usage.hints_used >= HINTS_PER_LEVEL:
        return HintResult(number=HINTS_PER_LEVEL, text=None)
    usage.hints_used += 1
    db.commit()
    return HintResult(number=usage.hints_used, text=hint_text(level.sequence_number, usage.hints_used))
