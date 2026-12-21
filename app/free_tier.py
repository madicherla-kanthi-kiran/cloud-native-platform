"""Free-tier deployment profile: stay inside zero-cost hosting limits.

Free hosting tiers typically give one small instance, limited memory,
ephemeral disk and a process that sleeps when idle. This module makes
those constraints explicit and checkable instead of discovering them
in production:

* ``FreeTierProfile`` -- the budget a deployment is aiming at
  (workers, memory, cache size, page size), overridable by env var.
* ``check_profile`` -- validates a profile and returns human-readable
  warnings for settings that would break or bill on a free tier
  (too many workers, unbounded page size, cache larger than the
  memory budget, ...). It never raises on a merely-expensive config;
  it reports, the operator decides.
* ``ETag`` helpers -- conditional GET support so repeat reads can be
  answered ``304 Not Modified`` with no body, cutting bandwidth and
  CPU on a sleeping free instance.
* ``BoundedResponseCache`` -- a small in-process LRU for GET payloads
  with TTL; sized by the profile so it cannot eat the whole instance.

Standard library only; nothing here talks to a cloud provider.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable, Mapping, Optional


def _env_int(env: Mapping[str, str], name: str, default: int) -> int:
    try:
        value = int(env.get(name, ""))
    except ValueError:
        return default
    return value if value > 0 else default


@dataclass(frozen=True)
class FreeTierProfile:
    """Conservative defaults that fit common free hosting tiers."""

    workers: int = 1
    memory_mb: int = 512
    cache_max_entries: int = 256
    cache_ttl_seconds: int = 300
    max_page_size: int = 100
    # Free tiers usually sleep when idle; a health check must be cheap
    # enough to serve as the wake-up request.
    health_check_path: str = "/health"

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "FreeTierProfile":
        environ = os.environ if env is None else env
        defaults = cls()
        return cls(
            workers=_env_int(environ, "WEB_CONCURRENCY", defaults.workers),
            memory_mb=_env_int(environ, "MEMORY_LIMIT_MB", defaults.memory_mb),
            cache_max_entries=_env_int(
                environ, "RESPONSE_CACHE_ENTRIES", defaults.cache_max_entries),
            cache_ttl_seconds=_env_int(
                environ, "RESPONSE_CACHE_TTL", defaults.cache_ttl_seconds),
            max_page_size=_env_int(
                environ, "MAX_PAGE_SIZE", defaults.max_page_size),
            health_check_path=environ.get(
                "HEALTH_CHECK_PATH", defaults.health_check_path),
        )


def check_profile(profile: FreeTierProfile) -> list[str]:
    """Return warnings for settings that risk cost or OOM on free tiers."""
    warnings: list[str] = []
    if profile.workers < 1:
        warnings.append("workers must be at least 1")
    elif profile.workers > 2:
        warnings.append(
            f"workers={profile.workers}: free tiers usually allow one "
            "small instance; extra workers multiply memory use")
    if profile.memory_mb < 128:
        warnings.append(
            f"memory_mb={profile.memory_mb}: below 128 MB the Python "
            "runtime plus framework may not fit")
    if profile.cache_max_entries > 4096:
        warnings.append(
            f"cache_max_entries={profile.cache_max_entries}: an unbounded "
            "in-process cache can exhaust free-tier memory")
    if profile.cache_ttl_seconds > 86400:
        warnings.append(
            "cache_ttl_seconds over a day risks serving very stale data "
            "after a free instance wakes from sleep")
    if profile.max_page_size > 500:
        warnings.append(
            f"max_page_size={profile.max_page_size}: large pages cost "
            "bandwidth and CPU on every request; paginate smaller")
    if not profile.health_check_path.startswith("/"):
        warnings.append("health_check_path should start with '/'")
    return warnings


def etag_for(payload) -> str:
    """Strong ETag for a JSON-serialisable payload (stable key order)."""
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                     default=str).encode("utf-8")
    return '"' + hashlib.sha256(raw).hexdigest()[:32] + '"'


def is_not_modified(if_none_match: Optional[str], etag: str) -> bool:
    """True when the client's cached copy is current (answer 304)."""
    if not if_none_match:
        return False
    candidates = [part.strip() for part in if_none_match.split(",")]
    return etag in candidates or "*" in candidates


def cache_control_header(ttl_seconds: int, *, public: bool = True) -> str:
    if ttl_seconds < 0:
        raise ValueError("ttl_seconds must not be negative")
    if ttl_seconds == 0:
        return "no-store"
    scope = "public" if public else "private"
    return f"{scope}, max-age={ttl_seconds}"


class BoundedResponseCache:
    """Thread-safe LRU cache for GET payloads, bounded by the profile."""

    def __init__(self, profile: Optional[FreeTierProfile] = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        profile = profile or FreeTierProfile()
        self.max_entries = profile.cache_max_entries
        self.ttl_seconds = profile.cache_ttl_seconds
        self._clock = clock
        self._entries: "OrderedDict[str, tuple[float, object]]" = OrderedDict()
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def get(self, key: str):
        now = self._clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return None
            stored_at, value = entry
            if now - stored_at > self.ttl_seconds:
                del self._entries[key]
                self._misses += 1
                return None
            self._entries.move_to_end(key)
            self._hits += 1
            return value

    def put(self, key: str, value) -> None:
        with self._lock:
            self._entries[key] = (self._clock(), value)
            self._entries.move_to_end(key)
            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)

    def invalidate(self, prefix: str = "") -> int:
        """Drop entries whose key starts with ``prefix``; return count."""
        with self._lock:
            keys = [k for k in self._entries if k.startswith(prefix)]
            for key in keys:
                del self._entries[key]
            return len(keys)

    def stats(self) -> dict:
        with self._lock:
            total = self._hits + self._misses
            return {
                "size": len(self._entries),
                "max_entries": self.max_entries,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": round(self._hits / total, 4) if total else 0.0,
            }
