"""Output guard: block any reply that looks like, or hashes to, a flag. Needs no plaintext flags."""

import re
from collections.abc import Set

from app.flags import hash_flag

SAFE_REPLY = (
    "Nice try, investigator. I don't hold the flags, and I wouldn't hand them over if I did. "
    "Show me your evidence and I'll tell you whether your reasoning holds up."
)
_DATALAB_RE = re.compile(r"(?i)datalab\s*\{")
_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,19}\s*\{\s*[^{}\n]{1,150}?\s*\}")


def contains_flag_leak(text: str, flag_hashes: Set[str], pepper: str) -> bool:
    if _DATALAB_RE.search(text):
        return True
    for match in _TOKEN_RE.finditer(text):
        candidate = re.sub(r"\s+", "", match.group(0))
        if hash_flag(candidate, pepper) in flag_hashes:
            return True
    return False
