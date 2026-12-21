# Benchmarks

Measured locally on 2026-12-21 (Python 3.12, single machine, synthetic/local workloads). These are reproducibility checks, not production capacity claims; rerun the command on your hardware before quoting a number.

`python scripts/benchmark.py`

```
1000 health requests in 7.68s = 130 req/s, 7.68 ms/req
```

In-process TestClient loop, so this measures handler overhead, not network or Kubernetes throughput. Test suite: `20 passed in 0.66s`. Manifest validation: `python scripts/validate_manifests.py`.
