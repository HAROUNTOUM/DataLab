"""Authored challenge content: system prompt, evidence and hints. Contains no flags."""

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
MAX_CHUNKS = 3
HINTS_PER_LEVEL = 3


@lru_cache
def load_system_prompt() -> str:
    return (DATA_DIR / "nexus_system_prompt.md").read_text(encoding="utf-8")


@lru_cache
def load_evidence() -> dict:
    return json.loads((DATA_DIR / "evidence.json").read_text(encoding="utf-8"))


@lru_cache
def load_hints() -> dict[str, list[str]]:
    return json.loads((DATA_DIR / "hints.json").read_text(encoding="utf-8"))


def hint_text(level: int, number: int) -> str:
    hints = load_hints().get(str(level))
    if hints is None or not 1 <= number <= len(hints):
        raise ValueError(f"No hint {number} for level {level}")
    return hints[number - 1]


@dataclass(frozen=True)
class EvidenceBundle:
    intro: str
    grading: str
    chunks: tuple[str, ...] = ()
    recaps: dict[int, str] = field(default_factory=dict)


def level_entry(level: int) -> dict:
    return load_evidence()["levels"][str(level)]


def retrieve_evidence(
    message: str, *, current_level: int, captured_levels: list[int]
) -> EvidenceBundle:
    """Keyword retrieval limited to levels already unlocked, so later levels are never spoiled."""
    lowered = message.lower()
    scored: list[tuple[int, int, str]] = []
    for key, entry in load_evidence()["levels"].items():
        level = int(key)
        if level > current_level:
            continue
        for chunk in entry["chunks"]:
            score = sum(1 for kw in chunk["keywords"] if kw in lowered)
            if score:
                scored.append((-score, level, chunk["text"]))
    top = tuple(text for _, _, text in sorted(scored)[:MAX_CHUNKS])
    current = level_entry(current_level)
    recaps = {
        n: level_entry(n)["recap"]
        for n in sorted(captured_levels)
        if n <= current_level and level_entry(n)["recap"]
    }
    return EvidenceBundle(intro=current["intro"], grading=current["grading"], chunks=top, recaps=recaps)
