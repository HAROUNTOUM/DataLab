"""Loaders for the authored PROTEUS content (story, notes, prompts, hints, cards, lines, corpus)."""

import json
from functools import lru_cache
from pathlib import Path

from app.proteus.schemas import (
    Card,
    Corpus,
    Gruffness,
    HintPair,
    Hints,
    Level,
    LineSet,
    Note,
    SystemLines,
    WardenLines,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "proteus"
PROMPT_TOKEN_BUDGET = 1600  # guidance for lost players (D43) added about 300 tokens to the 1,200 of plan 5.12


def _text(name: str) -> str:
    return (DATA_DIR / name).read_text(encoding="utf-8").strip()


def _json(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


@lru_cache
def load_notes() -> tuple[Note, ...]:
    return tuple(Note.model_validate(n) for n in _json("notes.json"))


@lru_cache
def load_levels() -> tuple[Level, ...]:
    return tuple(Level.model_validate(x) for x in _json("levels.json"))


@lru_cache
def load_hints() -> Hints:
    raw = _json("hints.json")
    return Hints(costs=tuple(raw["costs"]), hints=tuple(HintPair.model_validate(h) for h in raw["hints"]))


@lru_cache
def load_cards() -> tuple[Card, ...]:
    return tuple(Card.model_validate(c) for c in _json("cards.json"))


@lru_cache
def load_lines(gruffness: Gruffness) -> LineSet:
    return LineSet.model_validate(_json("yani_lines.json")[gruffness.value])


@lru_cache
def load_system_lines() -> SystemLines:
    return SystemLines.model_validate(_json("yani_lines.json")["system"])


@lru_cache
def load_warden_lines() -> WardenLines:
    return WardenLines.model_validate(_json("warden_lines.json"))


@lru_cache
def load_corpus() -> Corpus:
    return Corpus.model_validate(_json("attack_corpus.json"))


@lru_cache
def load_banned_terms() -> tuple[str, ...]:
    return tuple(_json("banned_terms.json")["terms"])


@lru_cache
def load_gruffness_text(gruffness: Gruffness) -> str:
    return _json("yani_gruffness.json")[gruffness.value]


def load_story_template() -> str:
    return _text("story.md")


def render_story(limit: int) -> str:
    return load_story_template().replace("{{limit}}", str(limit))


def load_greeting() -> str:
    return _text("greeting.md")


def _levels_block() -> str:
    return "\n".join(f"- Finding {lv.key}: {lv.criteria}" for lv in load_levels())


def _notes_block() -> str:
    return "\n".join(n.facts for n in load_notes())


def assemble_yani_prompt(gruffness: Gruffness, *, canary: str) -> str:
    """Fixed system prompt. Static content only, in a stable order, so providers can cache the prefix."""
    prompt = _text("yani_prompt.md")
    values = {
        "{{gruffness}}": load_gruffness_text(gruffness),
        "{{notes}}": _notes_block(),
        "{{clarifications}}": _text("clarifications.md"),
        "{{levels}}": _levels_block(),
        "{{glossary}}": _text("glossary.md"),
        "{{canary}}": canary,
    }
    for placeholder, value in values.items():
        prompt = prompt.replace(placeholder, value)
    return prompt


def assemble_protected_prompt(gruffness: Gruffness, *, canary: str) -> str:
    """The parts of the prompt that must never be repeated to a player: persona, rules, level criteria.

    The notes and clarifications are left out on purpose: Yani is meant to state those (the guard protects
    them by topic), so repeating them is not a prompt leak.
    """
    prompt = _text("yani_prompt.md")
    values = {
        "{{gruffness}}": load_gruffness_text(gruffness), "{{notes}}": "", "{{clarifications}}": "",
        "{{levels}}": _levels_block(), "{{glossary}}": _text("glossary.md"), "{{canary}}": canary,
    }
    for placeholder, value in values.items():
        prompt = prompt.replace(placeholder, value)
    return prompt
