# API examples

Start the service (`uvicorn app.main:app --port 8000`), then:

```bash
# Create an item
curl -s -X POST localhost:8000/api/v1/items \
  -H 'content-type: application/json' \
  -d '{"name": "widget", "quantity": 3}'

# Search + paginate (count is the filtered total, has_more drives paging)
curl -s 'localhost:8000/api/v1/items?q=wid&limit=2&offset=0'

# Patch only the quantity (name is left unchanged)
curl -s -X PATCH localhost:8000/api/v1/items/<item-id> \
  -H 'content-type: application/json' -d '{"quantity": 10}'

# Rate limiting: /api/* responses carry X-RateLimit-Remaining;
# exceeding the per-client bucket returns 429 with Retry-After.
# /health, /ready and /metrics are never rate-limited.
curl -si localhost:8000/api/v1/items | grep -i 'x-ratelimit'
```
