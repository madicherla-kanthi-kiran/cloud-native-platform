# Examples

- `docker compose up --build` — local stack (see docker-compose.yml).
- `python scripts/validate_manifests.py` — validate k8s/Helm manifests without a cluster.
- `python scripts/benchmark.py` — in-process health-endpoint timing; results in docs/BENCHMARKS.md.
- `kubectl apply -k k8s/` — Kustomize overlay; review k8s/secret.example.yaml first and never commit a real secret.
