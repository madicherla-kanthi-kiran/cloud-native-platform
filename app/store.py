"""Thread-safe in-memory store.

Local development and tests run without external services. In production the
same repository interface is backed by PostgreSQL (see db/migrations), while
Redis holds cache and rate-limit counters. Keeping the interface small makes
that swap a one-file change instead of a rewrite.
"""
import threading
import time
import uuid


class ItemStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._items = {}

    def create(self, name: str, quantity: int) -> dict:
        item = {
            "id": str(uuid.uuid4()),
            "name": name,
            "quantity": quantity,
            "created_at": time.time(),
        }
        with self._lock:
            self._items[item["id"]] = item
        return dict(item)

    def get(self, item_id: str):
        with self._lock:
            item = self._items.get(item_id)
            return dict(item) if item else None

    def list(self, limit: int = 50):
        with self._lock:
            items = sorted(self._items.values(), key=lambda x: x["created_at"])
            return [dict(i) for i in items[:limit]]

    def delete(self, item_id: str) -> bool:
        with self._lock:
            return self._items.pop(item_id, None) is not None

    def count(self) -> int:
        with self._lock:
            return len(self._items)
