import pytest
from pydantic import ValidationError

from app.flags import hash_flag, normalize_flag, verify_flag
from app.schemas import FlagSubmitRequest, RegisterRequest
from app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.services.rate_limit import SlidingWindowLimiter


def test_hash_flag_is_deterministic_and_pepper_dependent():
    assert hash_flag("A", "p" * 32) == hash_flag("A", "p" * 32)
    assert hash_flag("A", "p" * 32) != hash_flag("A", "q" * 32)
    assert "A" not in hash_flag("A", "p" * 32)


def test_normalize_only_strips_whitespace():
    assert normalize_flag("  X{y} \n") == "X{y}"
    assert normalize_flag("x{Y}") == "x{Y}"


def test_verify_flag():
    h = hash_flag("DATALAB{x}", "p" * 32)
    assert verify_flag(" DATALAB{x} ", h, "p" * 32)
    assert not verify_flag("DATALAB{X}", h, "p" * 32)


def test_password_hashing_roundtrip():
    h = hash_password("a-long-password")
    assert h != "a-long-password"
    assert verify_password("a-long-password", h)
    assert not verify_password("other", h)


def test_access_token_roundtrip_and_tamper():
    token = create_access_token("abc")
    assert decode_access_token(token) == "abc"
    assert decode_access_token(token + "x") is None
    assert decode_access_token("garbage") is None


def test_rate_limiter_blocks_after_limit_and_recovers():
    now = {"t": 0.0}
    lim = SlidingWindowLimiter(max_events=2, window_seconds=10, clock=lambda: now["t"])
    assert lim.allow("k") and lim.allow("k")
    assert not lim.allow("k")
    assert lim.allow("other")
    now["t"] = 11.0
    assert lim.allow("k")


def test_schema_validation():
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@b.com", display_name="x", password="short")
    with pytest.raises(ValidationError):
        FlagSubmitRequest(session_id="s", level=1, flag="x" * 500)
    with pytest.raises(ValidationError):
        FlagSubmitRequest(session_id="s", level=0, flag="x")
