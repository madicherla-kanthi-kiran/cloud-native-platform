"""Idempotency-Key support for safe client retries.

A client that times out after ``POST /api/v1/items`` cannot tell whether
the item was created. Retrying blindly creates a duplicate. With an
``Idempotency-Key`` header the first response is remembered for a TTL
window and an identical retry replays it instead of creating again --
the pattern payment APIs use, applied here to item creation.

Semantics (see docs/IDEMPOTENCY.md):
- same key + same payload  -> replay the original response
- same key + other payload -> conflict (the key was reused wrongly)
- key older than the TTL   -> treated as new
- no key                   -> unchanged behaviour, duplicates allowed

This store is in-process, matching the in-memory item store used for
local runs and tests. In production the same interface belongs in
PostgreSQL (unique key + stored response, written in the same
transaction as the item) or Redis (``SET key NX EX ttl``); the route
handler does not change. A per-process store alone is NOT enough
behind multiple replicas -- each pod would remember different keys.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Callable

__all__ = ["IdempotencyStore", "IdempotencyConflict", "fingerprint"]


class IdempotencyConflict(Exception):
    """Key was already used with a different payload."""


def fingerprint(payload: dict) -> str:
    """Stable hash of a JSON payload, independent of key order."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class IdempotencyStore:
    def __init__(self, ttl_seconds: float = 86_400, max_entries: int = 10_000,
                 clock: Callable[[], float] = time.monotonic):
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        if max_entries < 1:
            raise ValueError("max_entries must be at least 1")
        self.ttl_seconds = float(ttl_seconds)
        self.max_entries = int(max_entries)
        self._clock = clock
        # key -> (fingerprint, response copy, stored_at); OrderedDict
        # doubles as LRU order for bounded eviction.
        self._entries: OrderedDict[str, tuple[str, dict, float]] = OrderedDict()
        self._lock = threading.Lock()

    def execute(self, key: str, payload_fingerprint: str,
                factory: Callable[[], dict]) -> tuple[dict, bool]:
        """Run ``factory`` once per key; replay on identical retries.

        Returns ``(response, replayed)``. Raises
        :class:`IdempotencyConflict` if the key exists with a
        different fingerprint. The lock is held while ``factory``
        runs: creation here is a fast in-memory insert, and holding
        the lock is what makes concurrent retries with the same key
        create exactly one item instead of racing. A database-backed
        version would use a unique constraint instead of a lock.
        """
        now = self._clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None and now - entry[2] < self.ttl_seconds:
                stored_fingerprint, response, _ = entry
                if stored_fingerprint != payload_fingerprint:
                    raise IdempotencyConflict(key)
                self._entries.move_to_end(key)
                return dict(response), True
            response = factory()
            self._entries[key] = (payload_fingerprint, dict(response), now)
            self._entries.move_to_end(key)
            self._evict(now)
            return dict(response), False

    def _evict(self, now: float) -> None:
        # Expired entries first, then least-recently-used, so memory
        # stays bounded even if clients mint endless unique keys.
        expired = [k for k, (_, _, at) in self._entries.items()
                   if now - at >= self.ttl_seconds]
        for k in expired:
            del self._entries[k]
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)

    def reset(self) -> None:
        with self._lock:
            self._entries.clear()
