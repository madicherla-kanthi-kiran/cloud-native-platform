"""Minimal Prometheus-style metrics without an extra dependency."""
import threading
import time


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.requests_total = 0
        self.errors_total = 0
        self.latency_seconds_total = 0.0
        self.started_at = time.time()

    def record(self, status_code: int, latency: float):
        with self._lock:
            self.requests_total += 1
            self.latency_seconds_total += latency
            if status_code >= 500:
                self.errors_total += 1

    def render(self, items: int) -> str:
        with self._lock:
            avg = (
                self.latency_seconds_total / self.requests_total
                if self.requests_total
                else 0.0
            )
            lines = [
                "# HELP http_requests_total Total HTTP requests served.",
                "# TYPE http_requests_total counter",
                f"http_requests_total {self.requests_total}",
                "# HELP http_errors_total Total 5xx responses.",
                "# TYPE http_errors_total counter",
                f"http_errors_total {self.errors_total}",
                "# HELP http_request_latency_seconds_avg Average request latency.",
                "# TYPE http_request_latency_seconds_avg gauge",
                f"http_request_latency_seconds_avg {avg:.6f}",
                "# HELP items_total Items currently stored.",
                "# TYPE items_total gauge",
                f"items_total {items}",
                "# HELP process_uptime_seconds Seconds since process start.",
                "# TYPE process_uptime_seconds gauge",
                f"process_uptime_seconds {time.time() - self.started_at:.1f}",
            ]
            return "\n".join(lines) + "\n"
