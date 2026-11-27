"""SQLAlchemy models (Guide section 9, plus Team for per-team LLM keys)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

CHALLENGE_ID = "hepatoscan"


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return uuid.uuid4().hex


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    join_code: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    # Populated in Phase 2 (encrypted at rest, never returned by any API).
    llm_base_url: Mapped[str | None] = mapped_column(String(300))
    llm_model: Mapped[str | None] = mapped_column(String(200))
    llm_api_key_ciphertext: Mapped[str | None] = mapped_column(Text)
    llm_key_last4: Mapped[str | None] = mapped_column(String(4))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Participant(Base):
    __tablename__ = "participants"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"))
    role: Mapped[str] = mapped_column(String(20), default="participant")
    team_role: Mapped[str] = mapped_column(String(20), default="member", server_default="member")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Level(Base):
    __tablename__ = "levels"
    __table_args__ = (UniqueConstraint("challenge_id", "sequence_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[str] = mapped_column(String(40), default=CHALLENGE_ID)
    sequence_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(120))
    difficulty: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    points: Mapped[int] = mapped_column(Integer, default=100)
    is_final: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # HMAC-SHA256(pepper, flag). The plaintext flag is never stored.
    flag_hash: Mapped[str] = mapped_column(String(64))


class ChallengeSession(Base):
    __tablename__ = "challenge_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), index=True)
    challenge_id: Mapped[str] = mapped_column(String(40), default=CHALLENGE_ID)
    current_level: Mapped[int] = mapped_column(Integer, default=1)
    total_score: Mapped[int] = mapped_column(Integer, default=0)
    # active | final_audit_available | completed | restarted
    status: Mapped[str] = mapped_column(String(30), default="active")
    final_audit_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CapturedFlag(Base):
    __tablename__ = "captured_flags"
    __table_args__ = (UniqueConstraint("session_id", "level_id", name="uq_session_level"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("challenge_sessions.id"), index=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("levels.id"))
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"))
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    points_awarded: Mapped[int] = mapped_column(Integer)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("challenge_sessions.id"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Investigation(Base):
    __tablename__ = "investigations"
    __table_args__ = (UniqueConstraint("session_id", "level_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("challenge_sessions.id"), index=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("levels.id"))
    hypothesis: Mapped[str | None] = mapped_column(Text)
    evidence_examined: Mapped[list] = mapped_column(JSON, default=list)
    reasoning: Mapped[list] = mapped_column(JSON, default=list)
    conclusion: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class LearningProfile(Base):
    __tablename__ = "learning_profiles"

    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), primary_key=True)
    demonstrated_strengths: Mapped[list] = mapped_column(JSON, default=list)
    concepts_to_reinforce: Mapped[list] = mapped_column(JSON, default=list)
    misconceptions: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    participant_id: Mapped[str | None] = mapped_column(ForeignKey("participants.id"), index=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("challenge_sessions.id"))
    event_type: Mapped[str] = mapped_column(String(60), index=True)
    event_data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class HintUsage(Base):
    """How many authored hints a session has revealed for a level (0-3)."""

    __tablename__ = "hint_usage"
    __table_args__ = (UniqueConstraint("session_id", "level_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("challenge_sessions.id"), index=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("levels.id"))
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class AuditRubric(Base):
    """Versioned acceptance rubric for the final audit (criteria are public, no secrets)."""

    __tablename__ = "audit_rubrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(Integer, unique=True)
    criteria: Mapped[list] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FinalAuditSubmission(Base):
    __tablename__ = "final_audit_submissions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("challenge_sessions.id"), index=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), index=True)
    audit_text: Mapped[str] = mapped_column(Text)
    rubric_version: Mapped[int] = mapped_column(Integer)
    # accepted | rejected | assessment_failed
    status: Mapped[str] = mapped_column(String(30), default="assessment_failed", index=True)
    assessment: Mapped[dict | None] = mapped_column(JSON)
    coverage: Mapped[list] = mapped_column(JSON, default=list)
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("participants.id"))
    decision_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
