"""Per-client token-bucket rate limiting.

The store docstring already promised Redis-backed rate-limit counters
in production; this module is the same interface in-process, so the
API enforces a limit locally and in tests with no external service.
Swap the dict for Redis ``INCR``/expiry (or a Lua token bucket) and
the middleware in ``app.main`` does not change.

Each client key (remote address by default) gets a bucket of
``capacity`` tokens refilling at ``refill_per_second``: short bursts
are fine, sustained abuse gets HTTP 429 with ``Retry-After``.
"""
from __future__ import annotations

import threading
import time

__all__ = ["RateLimiter"]


class RateLimiter:
    def __init__(self, capacity: int, refill_per_second: float,
                 clock=time.monotonic):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        if refill_per_second <= 0:
            raise ValueError("refill_per_second must be positive")
        self.capacity = float(capacity)
        self.refill_per_second = float(refill_per_second)
        self._clock = clock
        self._buckets: dict[str, list[float]] = {}  # key -> [tokens, updated]
        self._lock = threading.Lock()

    def check(self, key: str) -> tuple[bool, int, float]:
        """Consume one token for ``key``.

        Returns ``(allowed, remaining, retry_after_seconds)``.
        """
        now = self._clock()
        with self._lock:
            tokens, updated = self._buckets.get(
                key, [self.capacity, now])
            tokens = min(self.capacity,
                         tokens + (now - updated) * self.refill_per_second)
            if tokens >= 1.0:
                tokens -= 1.0
                self._buckets[key] = [tokens, now]
                return True, int(tokens), 0.0
            self._buckets[key] = [tokens, now]
            retry_after = (1.0 - tokens) / self.refill_per_second
            return False, 0, retry_after

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
