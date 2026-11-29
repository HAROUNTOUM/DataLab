"""Token counting for prompt budgets. Uses tiktoken when it can load, else a words-based estimate."""

import re
from functools import lru_cache


@lru_cache
def _encoder():
    try:
        import tiktoken

        return tiktoken.get_encoding("cl100k_base")
    except Exception:  # noqa: BLE001 - offline or missing vocabulary: fall back to the estimate
        return None


def count_tokens(text: str) -> int:
    """An approximation (cl100k) good enough to budget prompts; real providers differ by about 10-20%."""
    encoder = _encoder()
    if encoder is not None:
        return len(encoder.encode(text))
    return max(1, round(len(re.findall(r"\w+|[^\w\s]", text)) * 1.15))
