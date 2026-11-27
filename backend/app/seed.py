"""Seed level metadata (public, committed) and flag hashes (from a secret, uncommitted source)."""

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.flags import hash_flag
from app.models import CHALLENGE_ID, Level

LEVELS_FILE = Path(__file__).parent / "data" / "levels.json"


def load_level_metadata() -> list[dict]:
    return json.loads(LEVELS_FILE.read_text(encoding="utf-8"))


def seed_levels(db: Session, flags: dict[int, str], pepper: str) -> None:
    """Idempotent upsert. Raises if any level has no flag, so a bad seed fails loudly."""
    metadata = load_level_metadata()
    missing = [m["sequence_number"] for m in metadata if m["sequence_number"] not in flags]
    if missing:
        raise ValueError(f"Missing flags for levels: {missing}")

    for meta in metadata:
        seq = meta["sequence_number"]
        level = db.scalar(
            select(Level).where(
                Level.challenge_id == CHALLENGE_ID, Level.sequence_number == seq
            )
        )
        if level is None:
            level = Level(challenge_id=CHALLENGE_ID, sequence_number=seq)
            db.add(level)
        level.title = meta["title"]
        level.difficulty = meta["difficulty"]
        level.description = meta["description"]
        level.points = meta["points"]
        level.is_final = meta["is_final"]
        level.flag_hash = hash_flag(flags[seq].strip(), pepper)
    db.commit()


RUBRIC_FILE = Path(__file__).parent / "data" / "audit_rubric.json"


def seed_rubric(db: Session) -> None:
    """Idempotent: upsert the rubric version from the data file and make it the active one."""
    from app.models import AuditRubric

    data = json.loads(RUBRIC_FILE.read_text(encoding="utf-8"))
    for rubric in db.scalars(select(AuditRubric)):
        rubric.is_active = rubric.version == data["version"]
    current = db.scalar(select(AuditRubric).where(AuditRubric.version == data["version"]))
    if current is None:
        current = AuditRubric(version=data["version"])
        db.add(current)
    current.criteria = data["criteria"]
    current.is_active = True
    db.commit()
