"""Scrub credentials from log output."""

import logging
import re
from collections.abc import Iterable

_PATTERNS = [
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"\btr_[A-Za-z0-9_-]{8,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"),
]
_KNOWN: set[str] = set()


def register_secret(value: str) -> None:
    """Make the redactor scrub this exact value everywhere (used for keys held only in memory)."""
    if len(value) >= 8:
        _KNOWN.add(value)


def unregister_secret(value: str) -> None:
    _KNOWN.discard(value)
_REDACTED = "[REDACTED]"
_installed = False


def redact(text: str, extra_secrets: Iterable[str] = ()) -> str:
    out = text
    for secret in (*extra_secrets, *_KNOWN):
        if secret:
            out = out.replace(secret, _REDACTED)
    out = _PATTERNS[0].sub(rf"\1{_REDACTED}", out)
    for pattern in _PATTERNS[1:]:
        out = pattern.sub(_REDACTED, out)
    return out


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        _scrub(record)
        return True


def _scrub(record: logging.LogRecord) -> None:
    """Rewrite a record only when it actually holds a secret, so other formatters keep their args."""
    try:
        message = record.getMessage()
    except Exception:  # noqa: BLE001 - a malformed record is left for the logger to report
        return
    cleaned = redact(message)
    if cleaned != message:
        record.msg = cleaned
        record.args = ()
    if record.exc_info:
        rendered = logging.Formatter().formatException(record.exc_info)
        scrubbed = redact(rendered)
        if scrubbed != rendered:
            record.exc_text = scrubbed
            record.exc_info = None


def install_redaction() -> None:
    """Redact every log record process-wide, whichever logger or handler emits it."""
    global _installed
    if _installed:
        return
    original = logging.getLogRecordFactory()

    def factory(*args, **kwargs) -> logging.LogRecord:
        record = original(*args, **kwargs)
        _scrub(record)
        return record

    logging.setLogRecordFactory(factory)
    _installed = True
