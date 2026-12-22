# Idempotency keys

`POST /api/v1/items` accepts an optional `Idempotency-Key` header so a
client can retry safely after a timeout instead of creating a
duplicate item. This is the same pattern payment APIs use: the client
generates one unique key per logical operation and reuses it on every
retry of that operation.

## Behaviour

| Request | Result |
| --- | --- |
| First request with a key | Item created, `201`, `Idempotency-Replayed: false` |
| Retry, same key, same payload | Original response replayed, `201`, `Idempotency-Replayed: true`, no new item |
| Same key, different payload | `409` — the key was reused for a different operation |
| Key older than the TTL | Treated as new; a fresh item is created |
| No header | Unchanged behaviour; every POST creates an item |
| Key empty, over 128 chars, or containing whitespace | `422` |

Payload comparison uses a SHA-256 fingerprint of the canonical JSON
(`name` after trimming, `quantity`), so JSON key order does not
matter but any value change is a conflict.

```bash
curl -X POST localhost:8000/api/v1/items \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: 9f1c2e7a-order-42' \
  -d '{"name": "widget", "quantity": 3}'
# Safe to repeat the exact command after a timeout:
# the second response has the same id and Idempotency-Replayed: true.
```

## Configuration

- `IDEMPOTENCY_TTL_SECONDS` (default `86400`, 24 hours) — how long a
  key is remembered.
- `IDEMPOTENCY_MAX_ENTRIES` (default `10000`) — memory bound; expired
  entries are evicted first, then least-recently-used.

## Honest limits

- The store is **in-process**, matching the in-memory item store used
  for local runs and tests. Behind multiple replicas each pod would
  remember different keys, so a retry landing on another pod could
  still duplicate. Production needs the shared version: PostgreSQL
  (unique key + stored response written in the same transaction as
  the item) or Redis (`SET key NX EX ttl`). The route handler and
  this contract do not change; only `app/idempotency.py` is swapped.
- Only item creation is covered. `PATCH` and `DELETE` are already
  naturally idempotent here (repeating them converges to the same
  state), so they do not take keys.
- A replay returns the response as first created, even if the item
  was patched or deleted afterwards — that is the point: the client
  learns what its original request did.
