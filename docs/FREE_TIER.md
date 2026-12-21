# Free-tier deployment profile

Free hosting tiers usually mean one small instance, limited memory,
ephemeral disk and a process that sleeps when idle.
`app.free_tier` makes those limits explicit and checkable:

- **`FreeTierProfile`** — the budget being aimed at (workers, memory,
  cache size/TTL, max page size), overridable by environment
  variable (`WEB_CONCURRENCY`, `MEMORY_LIMIT_MB`,
  `RESPONSE_CACHE_ENTRIES`, `RESPONSE_CACHE_TTL`, `MAX_PAGE_SIZE`,
  `HEALTH_CHECK_PATH`). Bad values fall back to defaults instead of
  crashing at boot.
- **`check_profile`** — returns warnings for settings that would
  break or bill on a free tier (many workers, an oversized cache,
  huge pages). It reports; the operator decides.
- **ETag helpers** (`etag_for`, `is_not_modified`,
  `cache_control_header`) — conditional GETs can be answered
  `304 Not Modified` with no body, cutting bandwidth and CPU.
- **`BoundedResponseCache`** — a small in-process LRU for GET
  payloads, sized by the profile so it cannot eat the instance.

```python
from app.free_tier import FreeTierProfile, check_profile

profile = FreeTierProfile.from_env()
for warning in check_profile(profile):
    print("free-tier warning:", warning)
```

This is a profile and a checker, not a deployment: nothing here
contacts a cloud provider, and free-tier terms should be verified
with the chosen host before relying on them.
