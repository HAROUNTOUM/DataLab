"""Uvicorn entrypoint: `uvicorn app.asgi:app`. Kept separate so importing app.main has no side effects."""

import logging

from app.main import create_app

_proteus_log = logging.getLogger("proteus")
_proteus_log.setLevel(logging.INFO)  # outcome lines reach the host logs (no secrets, no message text)
if not _proteus_log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s %(message)s"))
    _proteus_log.addHandler(_handler)

app = create_app()
