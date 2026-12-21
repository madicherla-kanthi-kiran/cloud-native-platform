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

    def list(self, limit: int = 50, offset: int = 0, query: str = ""):
        """Newest-stable page of items, optionally filtered by name.

        Ordering is by creation time with the id as tie-breaker, so
        pages do not overlap or skip rows when items share a timestamp.
        ``query`` is a case-insensitive substring match on the name.
        """
        with self._lock:
            items = sorted(self._items.values(),
                           key=lambda x: (x["created_at"], x["id"]))
            if query:
                needle = query.lower()
                items = [i for i in items if needle in i["name"].lower()]
            return [dict(i) for i in items[offset:offset + limit]]

    def update(self, item_id: str, name=None, quantity=None):
        """Patch provided fields only; ``None`` means "leave unchanged".

        Returns the updated item, or ``None`` if it does not exist.
        ``updated_at`` is set on every successful patch.
        """
        with self._lock:
            item = self._items.get(item_id)
            if item is None:
                return None
            if name is not None:
                item["name"] = name
            if quantity is not None:
                item["quantity"] = quantity
            item["updated_at"] = time.time()
            return dict(item)

    def delete(self, item_id: str) -> bool:
        with self._lock:
            return self._items.pop(item_id, None) is not None

    def count(self, query: str = "") -> int:
        with self._lock:
            if not query:
                return len(self._items)
            needle = query.lower()
            return sum(1 for i in self._items.values()
                       if needle in i["name"].lower())
