import logging

from pydantic import SecretStr

from app.llm.redaction import RedactingFilter, redact


def test_redacts_bearer_and_known_token_shapes():
    text = "Authorization: Bearer abc.def-123_XYZ and key sk-abcdef1234567890 and tr_ABCDEF123456"
    out = redact(text)
    assert "abc.def-123_XYZ" not in out
    assert "sk-abcdef1234567890" not in out
    assert "tr_ABCDEF123456" not in out


def test_redacts_registered_secret_values():
    out = redact("the key is opaque-value-12345 ok", extra_secrets=["opaque-value-12345"])
    assert "opaque-value-12345" not in out


def test_filter_scrubs_log_records(caplog):
    logger = logging.getLogger("redaction-test")
    logger.addFilter(RedactingFilter())
    with caplog.at_level(logging.INFO, logger="redaction-test"):
        logger.info("calling with Authorization: Bearer topsecrettoken123")
        logger.info("args %s", "Bearer anothersecret456")
    joined = " ".join(r.getMessage() for r in caplog.records)
    assert "topsecrettoken123" not in joined and "anothersecret456" not in joined


def test_secretstr_does_not_render():
    assert "hunter2hunter2" not in repr(SecretStr("hunter2hunter2"))


def test_clean_records_keep_their_args_for_custom_formatters():
    """uvicorn's access formatter unpacks record.args, so untouched records must stay untouched."""
    from app.llm.redaction import _scrub

    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                               ("127.0.0.1:1", "GET", "/health", "1.1", 200), None)
    _scrub(record)
    assert record.args == ("127.0.0.1:1", "GET", "/health", "1.1", 200)
    leaky = logging.LogRecord("x", logging.INFO, "", 0, "auth %s", ("Bearer abcdef123456",), None)
    _scrub(leaky)
    assert "abcdef123456" not in leaky.getMessage()
