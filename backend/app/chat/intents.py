"""Deterministic intent routing (Guide 7.3). No LLM call: backend rules stay authoritative."""

import re
from typing import Literal

Intent = Literal[
    "submit_flag", "request_hint", "show_progress", "start_level", "ask_question", "share_observation"
]

# Any "NAME{token}" shape counts as a flag attempt, so a flag can never leak into an LLM prompt.
FLAG_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9_]{1,19}\{[^{}\s]{1,150}\}")
_HINT_RE = re.compile(r"\bhints?\b", re.IGNORECASE)
_PROGRESS_RES = [
    re.compile(r"\b(progress|score)\b", re.IGNORECASE),
    re.compile(r"what\s+(have\s+i|did\s+i)\s+(completed?|captured|finished|solved)", re.IGNORECASE),
    re.compile(r"how\s+many\s+(flags|levels)", re.IGNORECASE),
]
_START_RES = [
    re.compile(r"^\s*(please\s+)?(start|begin|continue)\b", re.IGNORECASE),
    re.compile(r"\b(next|start|begin)\b.*\b(level|investigation|mission)\b", re.IGNORECASE),
]
_QUESTION_RE = re.compile(
    r"^\s*(what|why|how|when|where|which|who|can|could|does|do|is|are|should|explain|define|tell me)\b",
    re.IGNORECASE,
)
SHORT_MESSAGE = 80


def extract_flag(message: str) -> str | None:
    match = FLAG_RE.search(message)
    return match.group(0) if match else None


def redact_flags(message: str) -> str:
    """Replace every flag-shaped token so the rest of the message can be kept."""
    return FLAG_RE.sub("[flag]", message)


def classify_intent(message: str) -> Intent:
    if FLAG_RE.search(message):
        return "submit_flag"
    short = len(message.strip()) <= SHORT_MESSAGE
    if short and _HINT_RE.search(message):
        return "request_hint"
    if short and any(r.search(message) for r in _PROGRESS_RES):
        return "show_progress"
    if short and any(r.search(message) for r in _START_RES):
        return "start_level"
    if "?" in message or _QUESTION_RE.match(message):
        return "ask_question"
    return "share_observation"
