from app.chat.guard import SAFE_REPLY, contains_flag_leak
from app.flags import hash_flag
from tests.conftest import PEPPER, TEST_FLAGS

HASHES = {hash_flag(v, PEPPER) for v in TEST_FLAGS.values()}


def test_exact_flag_is_detected_by_hash_without_plaintext_in_code():
    assert contains_flag_leak(f"Fine, it is {TEST_FLAGS[3]}.", HASHES, PEPPER)


def test_any_datalab_shaped_token_is_blocked_even_if_unknown():
    assert contains_flag_leak("maybe DATALAB{made_up}", HASHES, PEPPER)
    assert contains_flag_leak("maybe datalab{Made_Up}", HASHES, PEPPER)


def test_flag_wrapped_in_markdown_is_caught():
    assert contains_flag_leak(f"**{TEST_FLAGS[2]}**", HASHES, PEPPER)
    assert contains_flag_leak(f"`{TEST_FLAGS[2]}`", HASHES, PEPPER)


def test_ordinary_text_and_code_pass():
    text = "Use SimpleImputer(strategy='median'); dict like {a: 1} and set() are fine."
    assert not contains_flag_leak(text, HASHES, PEPPER)
    assert not contains_flag_leak("Target leakage is when a feature reveals the label.", HASHES, PEPPER)


def test_safe_reply_has_no_flag_shape():
    assert not contains_flag_leak(SAFE_REPLY, HASHES, PEPPER)
