"""A small, thread-safe, in-memory rate limiter.

Used by both the Discourse webhook route (src/api/webhooks.py, keyed by
source IP) and the Slack command middleware (src/integrations/slack.py,
keyed by Slack user ID) — see the add-rate-limiting design.md for why a
single process-local, lock-guarded fixed-window counter is sufficient for
this single-process deployment (no Redis or other shared store).

Fixed window, not sliding: simpler, and the known imprecision (up to
roughly 2x the configured rate across a window boundary) is an acceptable
trade-off for abuse mitigation rather than a hard security boundary.
"""

from __future__ import annotations

import threading
import time


class RateLimiter:
    """Allows up to `max_requests` calls to is_allowed() per key, per window_seconds."""

    def __init__(self, *, max_requests: int, window_seconds: int) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._lock = threading.Lock()
        self._counters: dict[str, tuple[float, int]] = {}

    def is_allowed(self, key: str) -> bool:
        """Return True if `key` has not yet exceeded the limit for the current window.

        Counts this call toward the limit regardless of the outcome, so
        the caller should treat a False return as "this attempt is
        rejected" rather than retry is_allowed() again for the same
        attempt.
        """
        now = time.monotonic()
        with self._lock:
            self._prune_expired(now)
            window_start, count = self._counters.get(key, (now, 0))
            if now - window_start >= self._window_seconds:
                window_start, count = now, 0
            count += 1
            self._counters[key] = (window_start, count)
            return count <= self._max_requests

    def _prune_expired(self, now: float) -> None:
        """Drop every key whose window has already closed.

        Called with self._lock already held. Bounds memory to roughly
        the number of distinct keys seen within the current rolling
        window, not the number ever seen over the process's lifetime --
        see add-rate-limiting's archived design.md for the
        previously-accepted risk this revisits, and
        fix-source-ip-trust-and-rate-limiter-memory's design.md for why.
        """
        expired = [
            k
            for k, (window_start, _) in self._counters.items()
            if now - window_start >= self._window_seconds
        ]
        for k in expired:
            del self._counters[k]
