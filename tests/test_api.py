from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.headers["X-Request-ID"]


def test_ready():
    assert client.get("/ready").json()["status"] == "ready"


def test_metrics_prometheus_format():
    client.get("/health")
    body = client.get("/metrics").text
    assert "http_requests_total" in body
    assert "# TYPE http_requests_total counter" in body


def test_item_lifecycle():
    created = client.post("/api/v1/items", json={"name": "widget", "quantity": 3})
    assert created.status_code == 201
    item_id = created.json()["id"]
    assert client.get(f"/api/v1/items/{item_id}").json()["name"] == "widget"
    assert client.delete(f"/api/v1/items/{item_id}").status_code == 204
    assert client.get(f"/api/v1/items/{item_id}").status_code == 404


def test_validation_rejects_bad_input():
    assert client.post("/api/v1/items", json={"name": ""}).status_code == 422
    assert client.post("/api/v1/items",
                       json={"name": "x", "quantity": -1}).status_code == 422
    assert client.get("/api/v1/items?limit=0").status_code == 422


def test_list_items():
    client.post("/api/v1/items", json={"name": "listed"})
    body = client.get("/api/v1/items").json()
    assert body["count"] >= 1
    assert any(i["name"] == "listed" for i in body["items"])
