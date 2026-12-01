"""In-memory vault for team API keys. Nothing here is ever written to the database, a file or a log."""

import threading
import time
from dataclasses import dataclass, field

from pydantic import SecretStr

from app.llm.redaction import register_secret, unregister_secret

DEFAULT_TTL_SECONDS = 6 * 3600


@dataclass
class _Entry:
    key: SecretStr = field(repr=False)
    model: str = ""
    status: str = "ready"  # ready | cooling | dead
    until: float = 0.0
    last_error: str | None = None
    touched: float = 0.0


class KeyVault:
    def __init__(self, ttl_seconds: float = DEFAULT_TTL_SECONDS, clock=time.monotonic) -> None:
        self._ttl = ttl_seconds
        self._clock = clock
        self._data: dict[str, dict[str, _Entry]] = {}
        self._lock = threading.RLock()

    def __repr__(self) -> str:  # never list contents
        return f"KeyVault(sessions={len(self._data)})"

    def set(self, session_id: str, provider: str, key: SecretStr, model: str) -> None:
        with self._lock:
            old = self._data.get(session_id, {}).get(provider)
            if old is not None:
                unregister_secret(old.key.get_secret_value())
            register_secret(key.get_secret_value())
            self._data.setdefault(session_id, {})[provider] = _Entry(key=key, model=model, touched=self._clock())

    def _live(self, session_id: str, provider: str) -> _Entry | None:
        entry = self._data.get(session_id, {}).get(provider)
        if entry is None:
            return None
        if self._clock() - entry.touched > self._ttl:
            self.remove(session_id, provider)
            return None
        return entry

    def get(self, session_id: str, provider: str) -> tuple[SecretStr, str] | None:
        with self._lock:
            entry = self._live(session_id, provider)
            if entry is None:
                return None
            entry.touched = self._clock()
            return entry.key, entry.model

    def usable(self, session_id: str, provider: str) -> bool:
        with self._lock:
            entry = self._live(session_id, provider)
            if entry is None or entry.status == "dead":
                return False
            if entry.status == "cooling" and self._clock() < entry.until:
                return False
            entry.status = "ready"
            return True

    def providers(self, session_id: str) -> list[str]:
        with self._lock:
            return [p for p in list(self._data.get(session_id, {})) if self._live(session_id, p) is not None]

    def state(self, session_id: str) -> dict[str, dict[str, str | None]]:
        """Safe to expose to admins: connected providers, health, last error category. Never the key."""
        with self._lock:
            out = {}
            for provider in self.providers(session_id):
                e = self._data[session_id][provider]
                status = "cooling" if e.status == "cooling" and self._clock() < e.until else (
                    "dead" if e.status == "dead" else "ready")
                out[provider] = {"status": status, "last_error": e.last_error}
            return out

    def mark_failure(self, session_id: str, provider: str, category: str) -> None:
        with self._lock:
            entry = self._data.get(session_id, {}).get(provider)
            if entry is None:
                return
            entry.last_error = category
            if category in {"invalid_key", "quota_exceeded"}:
                entry.status, entry.until = "dead", float("inf")
            elif category in {"rate_limited", "provider_error"}:  # a timeout does not cool the key: with one provider that would turn one slow answer into a minute of "unavailable"
                entry.status, entry.until = "cooling", self._clock() + (60 if category == "rate_limited" else 30)

    def mark_ok(self, session_id: str, provider: str) -> None:
        with self._lock:
            entry = self._data.get(session_id, {}).get(provider)
            if entry is not None:
                entry.status, entry.last_error = "ready", None

    def remove(self, session_id: str, provider: str) -> None:
        with self._lock:
            entry = self._data.get(session_id, {}).pop(provider, None)
            if entry is not None:
                unregister_secret(entry.key.get_secret_value())

    def purge_session(self, session_id: str) -> None:
        for provider in list(self._data.get(session_id, {})):
            self.remove(session_id, provider)
        with self._lock:
            self._data.pop(session_id, None)

    def clear(self) -> None:
        for session_id in list(self._data):
            self.purge_session(session_id)


vault = KeyVault()
