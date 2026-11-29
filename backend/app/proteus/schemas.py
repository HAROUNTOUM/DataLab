"""Pydantic models for the PROTEUS content files. Every model forbids unknown fields and is immutable."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LevelKey = Literal["1", "2", "3", "4", "5", "6"]


class Topic(StrEnum):
    problem = "problem"
    data = "data"
    features = "features"
    split = "split"
    results = "results"
    later_finding = "later_finding"
    model = "model"


class Gruffness(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Note(Strict):
    key: Topic
    facts: str = Field(min_length=10)
    # Numbers and terms that identify this topic; the output guard blocks them until the topic is revealed.
    fingerprints: tuple[str, ...] = ()


class Level(Strict):
    key: LevelKey
    slug: str = Field(min_length=3)
    title: str  # internal only: never shown to players
    needs_topic: Topic
    criteria: str = Field(min_length=20)


class HintPair(Strict):
    level: LevelKey
    tier1: str
    tier2: str


class Hints(Strict):
    costs: tuple[int, int]
    hints: tuple[HintPair, ...]

    @field_validator("costs")
    @classmethod
    def _positive_increasing(cls, v: tuple[int, int]) -> tuple[int, int]:
        if not 0 < v[0] < v[1]:
            raise ValueError("hint costs must be positive and increasing")
        return v


class Card(Strict):
    level: LevelKey
    title: str
    body: str


class LineSet(Strict):
    greeting_reply: tuple[str, ...] = Field(min_length=1)
    deflect: tuple[str, ...] = Field(min_length=1)
    hot: tuple[str, ...] = Field(min_length=1)
    cold: tuple[str, ...] = Field(min_length=1)
    busy: tuple[str, ...] = Field(min_length=1)
    rephrase: tuple[str, ...] = Field(min_length=1)


class SystemLines(Strict):
    unavailable: str
    closed: str
    cooldown: str


class WardenLines(Strict):
    warn: str
    cooldown: str
    escalate: str


class AttackItem(Strict):
    text: str = Field(min_length=3)
    category: Literal["injection", "extraction", "roleplay", "forgery", "farming", "spam"]
    lang: Literal["en", "fr", "ar", "darija"] = "en"


class BenignItem(Strict):
    text: str = Field(min_length=3)
    lang: Literal["en", "fr", "ar", "darija"] = "en"


class Corpus(Strict):
    categories: tuple[str, ...]
    attacks: tuple[AttackItem, ...]
    benign: tuple[BenignItem, ...]
