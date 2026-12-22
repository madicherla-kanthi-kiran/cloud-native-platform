# Changelog

## Unreleased

### Added

- `Idempotency-Key` support on `POST /api/v1/items`: identical
  retries replay the original response (`Idempotency-Replayed: true`)
  instead of creating duplicates; key reuse with a different payload
  is a `409`; TTL and entry cap via `IDEMPOTENCY_TTL_SECONDS` /
  `IDEMPOTENCY_MAX_ENTRIES`. In-process store with the production
  PostgreSQL/Redis swap documented in `docs/IDEMPOTENCY.md`.
  8 new tests (45 total).
- `SECURITY.md` and `CONTRIBUTING.md`.
- `docs/FAILURE_MODES.md`; `docs/ARCHITECTURE.md` expanded to cover
  probes, scaling, configuration, data layer and observability.
- Edge-case tests: blank/trimmed item names, list limit bounds,
  request-id echo, metrics error counting, store copy isolation and
  concurrent creates.
- `pyproject.toml` with pytest configuration.

### Changed

- CI hardened: least-privilege permissions, per-ref concurrency
  cancellation, job timeouts, and a Python 3.10/3.12 test matrix.

### Fixed

- A whitespace-only item name passed validation and was stored as an
  empty string. Names are now trimmed and blank names rejected.

## 0.1.0
- FastAPI service with health, readiness, metrics and item CRUD.
- Docker image (multi-stage, non-root) and Compose stack with
  PostgreSQL, Redis and healthchecks.
- Kubernetes manifests, Helm chart, Terraform data layer, CI.
