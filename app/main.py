import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator

from . import __version__
from .config import settings
from .metrics import Metrics
from .store import ItemStore

app = FastAPI(title="Cloud Native Platform", version=__version__)
store = ItemStore()
metrics = Metrics()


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
    response = await call_next(request)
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
def create_item(payload: ItemIn):
    return store.create(payload.name, payload.quantity)


@app.get("/api/v1/items")
def list_items(limit: int = 50):
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="limit must be 1..500")
    return {"items": store.list(limit), "count": store.count()}


@app.get("/api/v1/items/{item_id}")
def get_item(item_id: str):
    item = store.get(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    return item


@app.delete("/api/v1/items/{item_id}", status_code=204)
def delete_item(item_id: str):
    if not store.delete(item_id):
        raise HTTPException(status_code=404, detail="item not found")
    return PlainTextResponse(status_code=204, content="")
