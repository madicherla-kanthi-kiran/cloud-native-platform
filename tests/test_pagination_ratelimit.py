import uuid

from fastapi.testclient import TestClient

from app.main import app, limiter
from app.ratelimit import RateLimiter
from app.store import ItemStore

client = TestClient(app)


def _unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


# -- store: pagination / search / update -------------------------------

def test_store_pagination_pages_do_not_overlap():
    store = ItemStore()
    for i in range(7):
        store.create(f"item-{i}", i)
    page1 = store.list(limit=3, offset=0)
    page2 = store.list(limit=3, offset=3)
    page3 = store.list(limit=3, offset=6)
    ids = [i["id"] for i in page1 + page2 + page3]
    assert len(ids) == len(set(ids)) == 7


def test_store_search_is_case_insensitive():
    store = ItemStore()
    store.create("Blue Widget", 1)
    store.create("red gadget", 1)
    assert [i["name"] for i in store.list(query="WIDGET")] == ["Blue Widget"]
    assert store.count("widget") == 1
    assert store.count() == 2


def test_store_update_patches_only_given_fields():
    store = ItemStore()
    item = store.create("widget", 3)
    updated = store.update(item["id"], quantity=10)
    assert updated["name"] == "widget"
    assert updated["quantity"] == 10
    assert "updated_at" in updated
    assert store.update("missing-id", quantity=1) is None


# -- API: pagination / search / patch ----------------------------------

def test_api_pagination_and_search():
    tag = _unique("pageprobe")
    for i in range(3):
        client.post("/api/v1/items", json={"name": f"{tag}-{i}"})
    body = client.get(f"/api/v1/items?q={tag}&limit=2&offset=0").json()
    assert body["count"] == 3
    assert len(body["items"]) == 2
    assert body["has_more"] is True
    rest = client.get(f"/api/v1/items?q={tag}&limit=2&offset=2").json()
    assert len(rest["items"]) == 1
    assert rest["has_more"] is False
    assert client.get("/api/v1/items?offset=-1").status_code == 422


def test_api_patch_item():
    created = client.post("/api/v1/items",
                          json={"name": _unique("patchme"), "quantity": 1})
    item_id = created.json()["id"]
    patched = client.patch(f"/api/v1/items/{item_id}",
                           json={"quantity": 42})
    assert patched.status_code == 200
    assert patched.json()["quantity"] == 42
    assert client.patch(f"/api/v1/items/{item_id}", json={}).status_code == 422
    assert client.patch("/api/v1/items/nope",
                        json={"quantity": 1}).status_code == 404
    client.delete(f"/api/v1/items/{item_id}")


# -- rate limiter --------------------------------------------------------

class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_rate_limiter_blocks_and_recovers():
    clock = FakeClock()
    rl = RateLimiter(capacity=2, refill_per_second=1.0, clock=clock)
    assert rl.check("client-a")[0] is True
    assert rl.check("client-a")[0] is True
    allowed, remaining, retry_after = rl.check("client-a")
    assert allowed is False and remaining == 0 and retry_after == 1.0
    # Other clients are unaffected; time refills the bucket.
    assert rl.check("client-b")[0] is True
    clock.now += 1.0
    assert rl.check("client-a")[0] is True


def test_api_rate_limit_returns_429_with_retry_after(monkeypatch):
    tiny = RateLimiter(capacity=1, refill_per_second=0.01)
    monkeypatch.setattr("app.main.limiter", tiny)
    assert client.get("/api/v1/items").status_code == 200
    blocked = client.get("/api/v1/items")
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"]
    # Probes are never rate-limited.
    assert client.get("/health").status_code == 200
    limiter.reset()
