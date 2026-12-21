# Rate limiting, pagination, search and patch updates

## Rate limiting (`app/ratelimit.py`)

Per-client token bucket on `/api/*`: burst capacity
`RATE_LIMIT_CAPACITY` (default 600) refilling at
`RATE_LIMIT_REFILL_PER_SECOND` (default 100). Responses carry
`X-RateLimit-Remaining`; exceeding the bucket returns **429** with
`Retry-After`. `/health`, `/ready` and `/metrics` are exempt so
probes and scraping keep working under load. The in-process limiter
mirrors the production design (Redis counters behind the same
interface); invalid env values fall back to defaults instead of
crashing at boot.

## Pagination and search

`GET /api/v1/items?limit=50&offset=0&q=widget` — `q` is a
case-insensitive name substring filter. The response adds `limit`,
`offset` and `has_more`; `count` is the filtered total. Ordering is
creation time with id tie-breaker, so pages never overlap or skip.

## Patch updates

`PATCH /api/v1/items/{id}` updates `name` and/or `quantity`, leaving
omitted fields unchanged and stamping `updated_at`. An empty patch
is 422; an unknown id is 404; blank names are rejected after
trimming, same as create.

## Measured locally

Rate-limiter check: ~1.06M checks/s in-process (single client key).
See `examples/curl_examples.md`.
