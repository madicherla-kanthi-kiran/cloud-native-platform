import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator

from . import __version__
from .config import settings
from .idempotency import IdempotencyConflict, IdempotencyStore, fingerprint
from .metrics import Metrics
from .ratelimit import RateLimiter
from .store import ItemStore

app = FastAPI(title="Cloud Native Platform", version=__version__)
store = ItemStore()
metrics = Metrics()
limiter = RateLimiter(settings.rate_limit_capacity,
                      settings.rate_limit_refill_per_second)
idempotency = IdempotencyStore(settings.idempotency_ttl_seconds,
                               settings.idempotency_max_entries)


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(default=1, ge=0, le=1_000_000)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        # "   " passes min_length but is not a name; store the trimmed
        # value so reads never return padding the caller did not mean.
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("name must not be blank")
        return trimmed


@app.middleware("http")
async def observe(request: Request, call_next):
    started = time.perf_counter()
    # Rate-limit the API surface only: health/readiness/metrics must
    # stay reachable for probes and scraping even under load.
    if request.url.path.startswith("/api/"):
        client = request.client.host if request.client else "unknown"
        allowed, remaining, retry_after = limiter.check(client)
        if not allowed:
            response = JSONResponse(
                status_code=429, content={"detail": "rate limit exceeded"})
            response.headers["Retry-After"] = str(max(1, round(retry_after)))
            response.headers["X-RateLimit-Remaining"] = "0"
            metrics.record(429, time.perf_counter() - started)
            return response
    else:
        remaining = None
    response = await call_next(request)
    if remaining is not None:
        response.headers["X-RateLimit-Remaining"] = str(remaining)
    latency = time.perf_counter() - started
    metrics.record(response.status_code, latency)
    response.headers["X-Request-ID"] = request.headers.get(
        "X-Request-ID", str(uuid.uuid4())
    )
    response.headers["X-Response-Time-ms"] = f"{latency * 1000:.2f}"
    return response


@app.get("/health")
def health():
    """Liveness: process is up. Never checks downstream services."""
    return {"status": "ok", "service": settings.service_name,
            "version": __version__, "environment": settings.environment}


@app.get("/ready")
def ready():
    """Readiness: safe to receive traffic."""
    return {"status": "ready", "items": store.count()}


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics():
    return metrics.render(store.count())


@app.post("/api/v1/items", status_code=201)
def create_item(payload: ItemIn, request: Request):
    """Create an item; honour ``Idempotency-Key`` for safe retries.

    Same key + same payload replays the original 201 response (with
    ``Idempotency-Replayed: true``) instead of creating a duplicate.
    Same key + different payload is a 409: the client reused a key
    for a different operation. No header keeps the old behaviour.
    """
    key = request.headers.get("Idempotency-Key")
    if key is None:
        return store.create(payload.name, payload.quantity)
    key = key.strip()
    if not key or len(key) > 128 or any(c.isspace() for c in key):
        raise HTTPException(
            status_code=422,
            detail="Idempotency-Key must be 1..128 chars, no whitespace")
    try:
        item, replayed = idempotency.execute(
            key,
            fingerprint({"name": payload.name,
                         "quantity": payload.quantity}),
            lambda: store.create(payload.name, payload.quantity),
        )
    except IdempotencyConflict:
        raise HTTPException(
            status_code=409,
            detail="Idempotency-Key already used with a different payload")
    return JSONResponse(
        status_code=201, content=item,
        headers={"Idempotency-Replayed": "true" if replayed else "false"})


@app.get("/api/v1/items")
def list_items(limit: int = 50, offset: int = 0, q: str = ""):
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="limit must be 1..500")
    if offset < 0:
        raise HTTPException(status_code=422, detail="offset must be >= 0")
    total = store.count(q)
    return {"items": store.list(limit, offset, q), "count": total,
            "limit": limit, "offset": offset,
            "has_more": offset + limit < total}


@app.get("/api/v1/items/{item_id}")
def get_item(item_id: str):
    item = store.get(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    return item


class ItemPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    quantity: int | None = Field(default=None, ge=0, le=1_000_000)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value):
        if value is None:
            return value
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("name must not be blank")
        return trimmed


@app.patch("/api/v1/items/{item_id}")
def patch_item(item_id: str, payload: ItemPatch):
    if payload.name is None and payload.quantity is None:
        raise HTTPException(status_code=422,
                            detail="provide name and/or quantity")
    item = store.update(item_id, payload.name, payload.quantity)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    return item


@app.delete("/api/v1/items/{item_id}", status_code=204)
def delete_item(item_id: str):
    if not store.delete(item_id):
        raise HTTPException(status_code=404, detail="item not found")
    return PlainTextResponse(status_code=204, content="")
