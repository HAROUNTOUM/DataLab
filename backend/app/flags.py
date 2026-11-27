"""Flag hashing and verification. Pure functions; no database access."""

import hashlib
import hmac


def normalize_flag(submitted: str) -> str:
    """Only leading/trailing whitespace is normalized (Guide 5.3)."""
    return submitted.strip()


def hash_flag(flag: str, pepper: str) -> str:
    return hmac.new(pepper.encode(), flag.encode(), hashlib.sha256).hexdigest()


def verify_flag(submitted: str, expected_hash: str, pepper: str) -> bool:
    candidate = hash_flag(normalize_flag(submitted), pepper)
    return hmac.compare_digest(candidate, expected_hash)
