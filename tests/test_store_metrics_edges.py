"""Edge cases: blank names, request ids, store and metrics units."""

import threading

from fastapi.testclient import TestClient

from app.main import app
from app.metrics import Metrics
from app.store import ItemStore

client = TestClient(app)


def test_whitespace_only_name_is_rejected():
    assert client.post("/api/v1/items", json={"name": "   "}).status_code == 422


def test_name_is_stored_trimmed():
    created = client.post("/api/v1/items", json={"name": "  padded  "})
    assert created.status_code == 201
    assert created.json()["name"] == "padded"
    client.delete(f"/api/v1/items/{created.json()['id']}")


def test_limit_upper_bound():
    assert client.get("/api/v1/items?limit=501").status_code == 422
    assert client.get("/api/v1/items?limit=500").status_code == 200


def test_caller_request_id_is_echoed():
    r = client.get("/health", headers={"X-Request-ID": "trace-123"})
    assert r.headers["X-Request-ID"] == "trace-123"


def test_metrics_counts_only_5xx_as_errors():
    metrics = Metrics()
    metrics.record(200, 0.01)
    metrics.record(404, 0.01)
    metrics.record(500, 0.02)
    body = metrics.render(items=0)
    assert "http_requests_total 3" in body
    assert "http_errors_total 1" in body


def test_store_returns_copies_not_references():
    store = ItemStore()
    item = store.create("widget", 1)
    item["name"] = "mutated"
    assert store.get(item["id"])["name"] == "widget"


def test_store_list_is_oldest_first_and_limited():
    store = ItemStore()
    for name in ["a", "b", "c"]:
        store.create(name, 1)
    assert [i["name"] for i in store.list(limit=2)] == ["a", "b"]
    assert store.count() == 3
    assert store.delete("missing-id") is False


def test_store_concurrent_creates_all_land():
    store = ItemStore()

    def create_many(tag):
        for i in range(50):
            store.create(f"{tag}-{i}", 1)

    threads = [threading.Thread(target=create_many, args=(t,)) for t in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert store.count() == 200
