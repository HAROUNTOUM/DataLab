"""One place that turns a flag-validation result into the transcript entries a participant sees."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat import content, templates
from app.chat.guard import contains_flag_leak
from app.chat.intents import redact_flags
from app.models import ChallengeSession, Conversation, Level
from app.services.flag_service import SubmissionResult

FLAG_PLACEHOLDER = "[flag submission]"
MIN_REASONING_CHARS = 20  # letters/digits left after the flag is removed


def compose_flag_reply(
    db: Session, session: ChallengeSession, level_sequence: int, result: SubmissionResult
) -> str:
    db.refresh(session)
    next_level = db.scalar(
        select(Level).where(
            Level.sequence_number == level_sequence + 1, Level.challenge_id == session.challenge_id
        )
    )
    recap = content.level_entry(level_sequence)["recap"] if result.status == "correct" else ""
    return templates.flag_reply(
        result,
        recap=recap,
        next_title=next_level.title if next_level and not next_level.is_final else None,
        final_audit_open=result.status == "correct" and session.status == "final_audit_available",
    )


def storable_user_text(db: Session, message: str, pepper: str) -> str:
    """Keep the participant's reasoning, with flags hidden; fall back to a placeholder if in doubt.

    Anything still containing a brace, or anything that looks like or hashes to a real flag,
    is never stored: a flag must not reach the database or a later model prompt.
    """
    redacted = redact_flags(message).strip()
    if "{" in redacted or "}" in redacted:
        return FLAG_PLACEHOLDER
    hashes = {h for h in db.scalars(select(Level.flag_hash))}
    if contains_flag_leak(redacted, hashes, pepper):
        return FLAG_PLACEHOLDER
    substance = re.sub(r"[^A-Za-z0-9]", "", redacted.replace("[flag]", ""))
    return redacted if len(substance) >= MIN_REASONING_CHARS else FLAG_PLACEHOLDER


def record_form_submission(
    db: Session, session: ChallengeSession, level_sequence: int, result: SubmissionResult
) -> None:
    """Flags sent through the form leave the same verdict in the transcript as chat does."""
    db.add(Conversation(session_id=session.id, role="user", content=FLAG_PLACEHOLDER))
    db.add(
        Conversation(
            session_id=session.id,
            role="assistant",
            content=compose_flag_reply(db, session, level_sequence, result),
        )
    )
    db.commit()
