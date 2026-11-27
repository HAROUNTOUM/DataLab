"""Persistent investigation and learning memory. Never touches flags, scores or progression."""

import re
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.memory.schemas import MAX_LIST_ITEMS, CleanObservation
from app.models import AuditEvent, ChallengeSession, Investigation, LearningProfile, Level

MAX_LEARNING_ITEMS = 10
SURFACE_THRESHOLD = 2  # a single slip is not a label (Guide 8.4)
ESTABLISHED_STRENGTH = 2
VIEW_LIMIT = 5
_KEYS = ("strengths", "concepts_to_reinforce", "misconceptions")


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def _same(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    if na == nb:
        return True
    short, long_ = sorted((na, nb), key=len)
    return len(short) >= 5 and short in long_


def _merge_unique(existing: list[str], new: tuple[str, ...]) -> list[str]:
    merged = list(existing)
    for item in new:
        if not any(item.lower() == m.lower() for m in merged):
            merged.append(item)
    return merged[-MAX_LIST_ITEMS:]


def merge_investigation(current: dict, obs: CleanObservation) -> dict:
    """Pure: returns new field values for an investigation row."""
    return {
        "hypothesis": obs.hypothesis or current.get("hypothesis"),
        "conclusion": obs.conclusion or current.get("conclusion"),
        "evidence_examined": _merge_unique(list(current.get("evidence_examined") or []), obs.evidence_examined),
        "reasoning": _merge_unique(list(current.get("reasoning") or []), obs.reasoning),
    }


def _bump(items: list[dict], text: str) -> list[dict]:
    out, hit = [], False
    for item in items:
        if not hit and _same(item["text"], text):
            out.append({"text": item["text"], "count": item["count"] + 1})
            hit = True
        else:
            out.append(dict(item))
    if not hit:
        out.append({"text": text, "count": 1})
    if len(out) > MAX_LEARNING_ITEMS:
        # Evict the weakest, oldest entry; established items stay.
        weakest = min(range(len(out)), key=lambda i: (out[i]["count"], i))
        out.pop(weakest)
    return out


def _without(items: list[dict], text: str) -> list[dict]:
    return [dict(i) for i in items if not _same(i["text"], text)]


def merge_learning(profile: dict, obs: CleanObservation) -> dict:
    """Pure and revisable: demonstrating a concept resolves earlier doubts about it."""
    strengths = [dict(i) for i in profile.get("strengths", [])]
    reinforce = [dict(i) for i in profile.get("concepts_to_reinforce", [])]
    misconceptions = [dict(i) for i in profile.get("misconceptions", [])]

    for concept in obs.demonstrated_concepts:
        strengths = _bump(strengths, concept)
        reinforce = _without(reinforce, concept)
        misconceptions = _without(misconceptions, concept)

    def established(text: str) -> bool:
        return any(_same(s["text"], text) and s["count"] >= ESTABLISHED_STRENGTH for s in strengths)

    for concept in obs.concepts_to_reinforce:
        if not established(concept):
            reinforce = _bump(reinforce, concept)
    for belief in obs.misconceptions:
        if not established(belief):
            misconceptions = _bump(misconceptions, belief)
    return {"strengths": strengths, "concepts_to_reinforce": reinforce, "misconceptions": misconceptions}


@dataclass(frozen=True)
class LearningView:
    strengths: tuple[str, ...] = ()
    concepts_to_reinforce: tuple[str, ...] = ()
    misconceptions: tuple[str, ...] = ()


def learning_view(profile: dict) -> LearningView:
    """What the model may see: only repeated observations count as needing reinforcement."""

    def top(key: str, minimum: int) -> tuple[str, ...]:
        items = [i for i in profile.get(key, []) if i["count"] >= minimum]
        items.sort(key=lambda i: -i["count"])
        return tuple(i["text"] for i in items[:VIEW_LIMIT])

    return LearningView(
        strengths=top("strengths", 1),
        concepts_to_reinforce=top("concepts_to_reinforce", SURFACE_THRESHOLD),
        misconceptions=top("misconceptions", SURFACE_THRESHOLD),
    )


def load_learning(db: Session, participant_id: str) -> dict:
    row = db.get(LearningProfile, participant_id)
    if row is None:
        return {k: [] for k in _KEYS}
    return {
        "strengths": list(row.demonstrated_strengths or []),
        "concepts_to_reinforce": list(row.concepts_to_reinforce or []),
        "misconceptions": list(row.misconceptions or []),
    }


def load_investigations(db: Session, session_id: str) -> dict[int, Investigation]:
    rows = db.execute(
        select(Level.sequence_number, Investigation)
        .join(Investigation, Investigation.level_id == Level.id)
        .where(Investigation.session_id == session_id)
    ).all()
    return {seq: inv for seq, inv in rows}


def save_observation(
    db: Session, participant_id: str, session_id: str, level_sequence: int, obs: CleanObservation
) -> bool:
    if obs.is_empty:
        return False
    if obs.has_investigation:
        level = db.scalar(select(Level).where(Level.sequence_number == level_sequence))
        if level is not None:
            inv = db.scalar(
                select(Investigation).where(
                    Investigation.session_id == session_id, Investigation.level_id == level.id
                )
            )
            if inv is None:
                inv = Investigation(session_id=session_id, level_id=level.id)
                db.add(inv)
            merged = merge_investigation(
                {
                    "hypothesis": inv.hypothesis,
                    "conclusion": inv.conclusion,
                    "evidence_examined": inv.evidence_examined,
                    "reasoning": inv.reasoning,
                },
                obs,
            )
            inv.hypothesis = merged["hypothesis"]
            inv.conclusion = merged["conclusion"]
            inv.evidence_examined = merged["evidence_examined"]
            inv.reasoning = merged["reasoning"]
    if obs.has_learning:
        merged_learning = merge_learning(load_learning(db, participant_id), obs)
        row = db.get(LearningProfile, participant_id)
        if row is None:
            row = LearningProfile(participant_id=participant_id)
            db.add(row)
        row.demonstrated_strengths = merged_learning["strengths"]
        row.concepts_to_reinforce = merged_learning["concepts_to_reinforce"]
        row.misconceptions = merged_learning["misconceptions"]
    db.add(
        AuditEvent(
            participant_id=participant_id,
            session_id=session_id,
            event_type="memory_saved",
            event_data={"level": level_sequence},
        )
    )
    db.commit()
    return True


def clear_memory(db: Session, participant_id: str) -> None:
    """Delete this participant's notes (all sessions) and learning profile. Audit history stays."""
    session_ids = select(ChallengeSession.id).where(ChallengeSession.participant_id == participant_id)
    db.execute(delete(Investigation).where(Investigation.session_id.in_(session_ids)))
    db.execute(delete(LearningProfile).where(LearningProfile.participant_id == participant_id))
    db.add(AuditEvent(participant_id=participant_id, event_type="memory_cleared"))
    db.commit()
