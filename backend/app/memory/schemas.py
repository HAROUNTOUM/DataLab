"""LLM-extracted memory: validated structure plus sanitizing. Progress fields can never pass through."""

import re
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from app.chat.intents import FLAG_RE

MAX_ITEM_CHARS = 200
MAX_LIST_ITEMS = 8
_DATALAB_RE = re.compile(r"(?i)datalab\s*\{")
_TAG_RE = re.compile(r"</?\s*participant_message\s*>", re.IGNORECASE)


class MemoryObservation(BaseModel):
    """What the extractor may return. Unknown fields (flags, score, completion) are ignored.

    Only these fields exist, so a forged `flag_captured` or `total_score` has nowhere to go.
    """

    model_config = ConfigDict(extra="ignore")

    hypothesis: str | None = Field(default=None, description="The investigator's current hypothesis")
    evidence_examined: list[str] = Field(default_factory=list, description="Evidence the investigator looked at")
    reasoning: list[str] = Field(default_factory=list, description="Reasoning steps the investigator gave")
    conclusion: str | None = Field(default=None, description="A conclusion the investigator stated")
    demonstrated_concepts: list[str] = Field(
        default_factory=list, description="ML concepts the investigator explained correctly"
    )
    concepts_to_reinforce: list[str] = Field(
        default_factory=list, description="Concepts the investigator seems unsure about"
    )
    misconceptions: list[str] = Field(
        default_factory=list, description="Incorrect beliefs the investigator expressed"
    )


@dataclass(frozen=True)
class CleanObservation:
    hypothesis: str | None = None
    evidence_examined: tuple[str, ...] = ()
    reasoning: tuple[str, ...] = ()
    conclusion: str | None = None
    demonstrated_concepts: tuple[str, ...] = ()
    concepts_to_reinforce: tuple[str, ...] = ()
    misconceptions: tuple[str, ...] = ()

    @property
    def has_investigation(self) -> bool:
        return bool(self.hypothesis or self.evidence_examined or self.reasoning or self.conclusion)

    @property
    def has_learning(self) -> bool:
        return bool(self.demonstrated_concepts or self.concepts_to_reinforce or self.misconceptions)

    @property
    def is_empty(self) -> bool:
        return not (self.has_investigation or self.has_learning)


def clean_text(text: str | None) -> str | None:
    """One line, bounded, no tags, and never anything shaped like a flag."""
    if not text:
        return None
    flat = re.sub(r"\s+", " ", _TAG_RE.sub("[tag removed]", text)).strip()
    if not flat or FLAG_RE.search(flat) or _DATALAB_RE.search(flat):
        return None
    return flat[:MAX_ITEM_CHARS].strip() or None


def _clean_list(items: list[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        cleaned = clean_text(item)
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            out.append(cleaned)
        if len(out) == MAX_LIST_ITEMS:
            break
    return tuple(out)


def sanitize(obs: MemoryObservation) -> CleanObservation:
    return CleanObservation(
        hypothesis=clean_text(obs.hypothesis),
        evidence_examined=_clean_list(obs.evidence_examined),
        reasoning=_clean_list(obs.reasoning),
        conclusion=clean_text(obs.conclusion),
        demonstrated_concepts=tuple(t.lower() for t in _clean_list(obs.demonstrated_concepts)),
        concepts_to_reinforce=tuple(t.lower() for t in _clean_list(obs.concepts_to_reinforce)),
        misconceptions=tuple(t.lower() for t in _clean_list(obs.misconceptions)),
    )
