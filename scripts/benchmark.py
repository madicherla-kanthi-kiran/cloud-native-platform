"""Measure in-process API throughput. Not a network benchmark."""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
N = 1000
start = time.perf_counter()
for _ in range(N):
    assert client.get("/health").status_code == 200
elapsed = time.perf_counter() - start
print(f"{N} health requests in {elapsed:.2f}s = {N / elapsed:.0f} req/s, "
      f"{elapsed / N * 1000:.2f} ms/req")
