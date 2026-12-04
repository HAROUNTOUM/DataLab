"""Tables for the PROTEUS game. One shared session per team; no API key is ever stored here."""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models import new_id, utcnow


class PSession(Base):
    __tablename__ = "p_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    code: Mapped[str] = mapped_column(String(8), unique=True, index=True)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("participants.id"))
    message_limit: Mapped[int] = mapped_column(Integer, default=30)
    messages_used: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="active")  # active | closed
    revealed: Mapped[list] = mapped_column(JSON, default=list)
    respect: Mapped[int] = mapped_column(Integer, default=1)
    strikes: Mapped[int] = mapped_column(Integer, default=0)
    score_adjust: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # points an organizer added or removed
    last_strike_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_flag_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PMember(Base):
    __tablename__ = "p_members"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("p_sessions.id"), index=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), unique=True)
    role: Mapped[str] = mapped_column(String(10), default="member")  # owner | member
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PMessage(Base):
    __tablename__ = "p_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("p_sessions.id"), index=True)
    role: Mapped[str] = mapped_column(String(10))  # user | assistant | system
    sender_id: Mapped[str | None] = mapped_column(ForeignKey("participants.id"))
    sender_name: Mapped[str] = mapped_column(String(80), default="")
    content: Mapped[str] = mapped_column(Text)
    provider: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PLevel(Base):
    __tablename__ = "p_levels"

    key: Mapped[str] = mapped_column(String(1), primary_key=True)
    flag_hash: Mapped[str] = mapped_column(String(64))
    flag_ciphertext: Mapped[str] = mapped_column(Text)


class PSolved(Base):
    __tablename__ = "p_solved"
    __table_args__ = (UniqueConstraint("session_id", "level_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("p_sessions.id"), index=True)
    level_key: Mapped[str] = mapped_column(String(1))
    solved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    solved_by: Mapped[str | None] = mapped_column(ForeignKey("participants.id"))


class PHint(Base):
    __tablename__ = "p_hints"
    __table_args__ = (UniqueConstraint("session_id", "level_key", "tier"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("p_sessions.id"), index=True)
    level_key: Mapped[str] = mapped_column(String(1))
    tier: Mapped[int] = mapped_column(Integer)
    cost: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PAttempt(Base):
    """One provider call: no content, no keys."""

    __tablename__ = "p_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("p_sessions.id"), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(30))
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PIncident(Base):
    __tablename__ = "p_incidents"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("p_sessions.id"), index=True)
    participant_id: Mapped[str | None] = mapped_column(ForeignKey("participants.id"))
    category: Mapped[str] = mapped_column(String(30))
    severity: Mapped[int] = mapped_column(Integer, default=1)
    action: Mapped[str] = mapped_column(String(20), default="deflect")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PSuspicion(Base):
    __tablename__ = "p_suspicion"

    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), primary_key=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    signals: Mapped[list] = mapped_column(JSON, default=list)
    allowlisted: Mapped[bool] = mapped_column(Boolean, default=False)
    last_hold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    messages_since_hold: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PHold(Base):
    """Single-use press-and-hold challenges (nonce + issue time), verified on the server clock."""

    __tablename__ = "p_holds"

    nonce: Mapped[str] = mapped_column(String(32), primary_key=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id"), index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class PApiKey(Base):
    """A key for an outside dashboard that reads the ranking. Only a hash is stored; the key is shown once."""

    __tablename__ = "p_api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    prefix: Mapped[str] = mapped_column(String(12))  # first characters, to recognise a key in the list
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PPurchase(Base):
    """Extra messages bought with points. The cost is fixed when the purchase is made."""

    __tablename__ = "p_purchases"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("p_sessions.id"), index=True)
    participant_id: Mapped[str | None] = mapped_column(ForeignKey("participants.id"))
    messages: Mapped[int] = mapped_column(Integer)
    cost: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PSetting(Base):
    """Switches an organizer flips while the game runs (no redeploy). Today: whether the challenge is closed."""
    __tablename__ = "p_settings"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(String(200), default="")
