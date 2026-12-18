# ADR-001: Split Liveness/Readiness Probes, Non-Root Containers, and Repository Abstraction

## Status
Accepted

## Context
Conflating liveness and readiness probes causes orchestrators to restart healthy application pods during transient downstream database brownouts, while root containers widen container-escape blast radius.

## Decision
- Separate `/health` (pure process liveness without DB I/O) from `/ready` (traffic readiness) and expose `/metrics` in Prometheus text format.
- Enforce non-root execution (`uid 10001`), read-only root filesystems, dropped Linux capabilities, and placeholder-only `.example` secrets in Kubernetes/Compose manifests.
- Abstract persistence behind an interface shared by PostgreSQL (`db/migrations/`) and a deterministic in-memory store for hermetic CI tests.

## Consequences
- Fast, dependency-free CI verification (`12 tests` + YAML/Helm/Terraform checks) without weakening production Kubernetes or AWS RDS security defaults.
