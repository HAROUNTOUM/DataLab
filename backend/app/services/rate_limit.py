"""In-process sliding-window rate limiter (single-instance; swap for Redis when scaling out)."""

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable


class SlidingWindowLimiter:
    def __init__(
        self,
        max_events: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max = max_events
        self._window = window_seconds
        self._clock = clock
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            events = self._events[key]
            while events and now - events[0] >= self._window:
                events.popleft()
            if len(events) >= self._max:
                return False
            events.append(now)
            return True

    def blocked(self, key: str) -> bool:
        """True when the key is at its limit. Does not record an event."""
        now = self._clock()
        with self._lock:
            events = self._events[key]
            while events and now - events[0] >= self._window:
                events.popleft()
            return len(events) >= self._max

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


FLAG_SUBMIT_LIMITER = SlidingWindowLimiter(max_events=10, window_seconds=60)
LOGIN_LIMITER = SlidingWindowLimiter(max_events=10, window_seconds=60)
REGISTER_LIMITER = SlidingWindowLimiter(max_events=10, window_seconds=60)
TEAM_JOIN_LIMITER = SlidingWindowLimiter(max_events=10, window_seconds=60)
LLM_KEY_TEST_LIMITER = SlidingWindowLimiter(max_events=5, window_seconds=60)
CHAT_LIMITER = SlidingWindowLimiter(max_events=30, window_seconds=60)
AUDIT_LIMITER = SlidingWindowLimiter(max_events=3, window_seconds=600)


def reset_all_limiters() -> None:
    for limiter in (
        FLAG_SUBMIT_LIMITER,
        LOGIN_LIMITER,
        REGISTER_LIMITER,
        TEAM_JOIN_LIMITER,
        LLM_KEY_TEST_LIMITER,
        CHAT_LIMITER,
        AUDIT_LIMITER,
    ):
        limiter.reset()
