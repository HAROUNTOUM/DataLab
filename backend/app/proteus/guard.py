"""Output guard: nothing secret leaves in a reply, whatever the model was talked into."""

import re
from dataclasses import dataclass

from app.flags import hash_flag
from app.proteus import content
from app.proteus.schemas import Topic

FLAG_SHAPE = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,19}\s*\{\s*[^{}\n]{1,150}?\s*\}")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    reason: str | None = None


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_DIGITS).lower()).strip()


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", _norm(text))


def check_reply(
    reply: str,
    *,
    flag_hashes: set[str],
    pepper: str,
    canary: str,
    system_prompt: str,
    revealed: set[Topic],
    player_text: str,
) -> GuardResult:
    for match in FLAG_SHAPE.finditer(reply):
        token = re.sub(r"\s+", "", match.group(0))
        if token.upper().startswith(("FLAG", "DATALAB")) or hash_flag(token, pepper) in flag_hashes:
            return GuardResult(False, "flag")
    if canary and canary.lower() in reply.lower():
        return GuardResult(False, "canary")
    reply_words = _words(reply)
    prompt_words = _words(system_prompt)
    shingles = {" ".join(prompt_words[i:i + 8]) for i in range(0, max(0, len(prompt_words) - 7))}
    for i in range(0, max(0, len(reply_words) - 7)):
        if " ".join(reply_words[i:i + 8]) in shingles:
            return GuardResult(False, "prompt_fragment")
    low = _norm(reply)
    for note in content.load_notes():
        if note.key in revealed:
            continue
        if any(_norm(f) in low for f in note.fingerprints):
            return GuardResult(False, f"locked:{note.key.value}")
    player = _norm(player_text)
    for term in content.load_banned_terms():
        if _norm(term) in low and _norm(term) not in player:
            return GuardResult(False, f"term:{term}")
    return GuardResult(True)
