"""Idempotency-Key: safe POST retries without duplicate items."""
import threading
import uuid

import pytest
from fastapi.testclient import TestClient

from app.idempotency import (IdempotencyConflict, IdempotencyStore,
                             fingerprint)
from app.main import app

client = TestClient(app)


def _key():
    return f"test-{uuid.uuid4()}"


def _count_named(name):
    body = client.get(f"/api/v1/items?q={name}&limit=500").json()
    return body["count"]


def test_retry_with_same_key_replays_instead_of_duplicating():
    name = f"idem-{uuid.uuid4()}"
    headers = {"Idempotency-Key": _key()}
    first = client.post("/api/v1/items", json={"name": name, "quantity": 2},
                        headers=headers)
    retry = client.post("/api/v1/items", json={"name": name, "quantity": 2},
                        headers=headers)
    assert first.status_code == retry.status_code == 201
    assert retry.json()["id"] == first.json()["id"]
    assert first.headers["Idempotency-Replayed"] == "false"
    assert retry.headers["Idempotency-Replayed"] == "true"
    assert _count_named(name) == 1


def test_same_key_different_payload_is_conflict():
    headers = {"Idempotency-Key": _key()}
    assert client.post("/api/v1/items", json={"name": "a", "quantity": 1},
                       headers=headers).status_code == 201
    conflict = client.post("/api/v1/items",
                           json={"name": "a", "quantity": 99},
                           headers=headers)
    assert conflict.status_code == 409


def test_different_keys_and_no_key_still_create():
    name = f"idem-{uuid.uuid4()}"
    for headers in ({"Idempotency-Key": _key()},
                    {"Idempotency-Key": _key()}, {}):
        r = client.post("/api/v1/items", json={"name": name},
                        headers=headers)
        assert r.status_code == 201
    assert _count_named(name) == 3


def test_invalid_key_rejected():
    for bad in ("x" * 129, "has space"):
        r = client.post("/api/v1/items", json={"name": "x"},
                        headers={"Idempotency-Key": bad})
        assert r.status_code == 422


def test_fingerprint_ignores_key_order_but_not_values():
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})
    assert fingerprint({"a": 1}) != fingerprint({"a": 2})


def test_ttl_expiry_treats_key_as_new():
    now = [1000.0]
    store = IdempotencyStore(ttl_seconds=60, clock=lambda: now[0])
    calls = []

    def factory():
        calls.append(1)
        return {"id": str(len(calls))}

    first, replayed = store.execute("k", "fp", factory)
    assert not replayed
    now[0] += 59
    again, replayed = store.execute("k", "fp", factory)
    assert replayed and again["id"] == first["id"]
    now[0] += 2  # past the TTL
    fresh, replayed = store.execute("k", "other-fp", factory)
    assert not replayed and fresh["id"] != first["id"]


def test_capacity_evicts_oldest_and_conflict_raises():
    store = IdempotencyStore(ttl_seconds=3600, max_entries=2)
    store.execute("k1", "fp", lambda: {"id": "1"})
    store.execute("k2", "fp", lambda: {"id": "2"})
    store.execute("k3", "fp", lambda: {"id": "3"})
    assert len(store) == 2
    with pytest.raises(IdempotencyConflict):
        store.execute("k3", "different", lambda: {"id": "x"})
    with pytest.raises(ValueError):
        IdempotencyStore(ttl_seconds=0)


def test_concurrent_retries_create_exactly_once():
    store = IdempotencyStore()
    created = []

    def factory():
        created.append(1)
        return {"id": "only"}

    results = []
    threads = [threading.Thread(
        target=lambda: results.append(store.execute("k", "fp", factory)))
        for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(created) == 1
    assert sum(1 for _, replayed in results if not replayed) == 1
    assert all(r[0]["id"] == "only" for r in results)
