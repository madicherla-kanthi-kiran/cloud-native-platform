import pytest

from app.free_tier import (
    BoundedResponseCache, FreeTierProfile, cache_control_header,
    check_profile, etag_for, is_not_modified,
)


def test_default_profile_is_free_friendly():
    profile = FreeTierProfile()
    assert profile.workers == 1
    assert check_profile(profile) == []


def test_profile_from_env_and_bad_values():
    profile = FreeTierProfile.from_env(
        {"WEB_CONCURRENCY": "2", "MEMORY_LIMIT_MB": "lots",
         "MAX_PAGE_SIZE": "-5", "HEALTH_CHECK_PATH": "/ready"})
    assert profile.workers == 2
    assert profile.memory_mb == 512  # typo falls back, never crashes boot
    assert profile.max_page_size == 100
    assert profile.health_check_path == "/ready"


def test_check_profile_warns_on_costly_settings():
    warnings = check_profile(FreeTierProfile(
        workers=8, memory_mb=64, cache_max_entries=100000,
        cache_ttl_seconds=999999, max_page_size=5000,
        health_check_path="health"))
    text = " ".join(warnings)
    assert "workers=8" in text
    assert "memory_mb=64" in text
    assert "cache_max_entries" in text
    assert "max_page_size=5000" in text
    assert "health_check_path" in text


def test_etag_conditional_get():
    etag = etag_for({"b": 2, "a": 1})
    assert etag == etag_for({"a": 1, "b": 2})  # key order independent
    assert etag != etag_for({"a": 1})
    assert is_not_modified(etag, etag) is True
    assert is_not_modified(f'"other", {etag}', etag) is True
    assert is_not_modified("*", etag) is True
    assert is_not_modified('"stale"', etag) is False
    assert is_not_modified(None, etag) is False


def test_cache_control_header():
    assert cache_control_header(300) == "public, max-age=300"
    assert cache_control_header(60, public=False) == "private, max-age=60"
    assert cache_control_header(0) == "no-store"
    with pytest.raises(ValueError):
        cache_control_header(-1)


def test_bounded_response_cache_ttl_eviction_invalidate():
    now = [0.0]
    profile = FreeTierProfile(cache_max_entries=2, cache_ttl_seconds=10)
    cache = BoundedResponseCache(profile, clock=lambda: now[0])
    cache.put("GET /items", [1])
    assert cache.get("GET /items") == [1]
    now[0] = 11.0
    assert cache.get("GET /items") is None  # expired
    cache.put("GET /a", 1); cache.put("GET /b", 2); cache.put("POST /c", 3)
    assert cache.get("GET /a") is None  # evicted, bounded by profile
    assert cache.invalidate("GET ") == 1
    assert cache.stats()["size"] == 1
