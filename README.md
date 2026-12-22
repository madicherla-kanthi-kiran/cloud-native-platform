# Cloud Native Platform

[![CI](https://github.com/madicherla-kanthi-kiran/cloud-native-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/madicherla-kanthi-kiran/cloud-native-platform/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
A small FastAPI service packaged the way it would run in production:
Docker, Docker Compose with PostgreSQL and Redis, Kubernetes manifests,
a Helm chart, Terraform for the AWS data layer, SQL migrations, CI, and
Prometheus-style metrics. The application code stays deliberately small;
the point of the project is the platform around it.

## Problem

A service that only runs on a laptop is not done. Production needs
probes that do not restart healthy pods during a database outage,
scaling with a floor and a ceiling, secrets kept out of git and out
of the image, migrations that apply in order, metrics an operator can
alert on, and a rollback path. This project wires those pieces around
a small CRUD API so each one can be read, tested and checked in CI.

## Architecture

```
client -> Ingress (nginx) -> Service -> Deployment (3-12 pods, HPA)
                                          |
                              FastAPI app (uvicorn, non-root)
                                /health  liveness, no downstream checks
                                /ready   readiness for traffic
                                /metrics Prometheus text format
                                /api/v1/items  CRUD
                                          |
                          PostgreSQL (source of truth, migrations)
                          Redis (cache / counters)
```

- **Liveness vs readiness** are separate on purpose. `/health` never
  touches the database, so a database outage does not restart every pod.
  `/ready` decides whether a pod receives traffic.
- **Config** comes from environment variables: ConfigMap for plain
  values, Secret for `DATABASE_URL` / `REDIS_URL`. Nothing is baked
  into the image.
- **Scaling**: HPA on CPU (65%) and memory (75%), 3 to 12 replicas,
  PodDisruptionBudget keeps at least 2 pods during voluntary disruptions,
  rolling updates with `maxUnavailable: 0`.
- **Security defaults**: non-root user (uid 10001), read-only root
  filesystem, all Linux capabilities dropped, `no-new-privileges` in
  Compose, encrypted RDS storage, data tier reachable only inside the VPC.
- **Safe retries**: `POST /api/v1/items` honours an
  `Idempotency-Key` header — an identical retry replays the original
  response instead of creating a duplicate, and reusing a key with a
  different payload is a `409`. See
  [docs/IDEMPOTENCY.md](docs/IDEMPOTENCY.md).
- **Local store**: tests and local runs use a thread-safe in-memory
  repository behind the same interface the PostgreSQL layer uses, so the
  test suite needs no external services. Schema lives in
  `db/migrations/` and is applied by Compose on first boot.

## Quickstart

```bash
pip install -r requirements-dev.txt
make test          # 45 tests
make run           # http://localhost:8000/docs
docker compose up --build   # api + postgres + redis
kubectl apply -k k8s/       # needs a cluster and the secret filled in
helm install platform helm/cloud-native-platform
```

## Benchmarks (measured)

Measured 21 December 2026, Python 3.12, single machine
(test count re-measured 22 December 2026):

- Tests: **45 passed** (API lifecycle, validation including blank
  names, metrics format, store concurrency, pagination and rate
  limiting, idempotency-key replay/conflict/TTL/concurrency, and
  manifest checks: probes, resources, HPA bounds, ingress routing,
  Compose healthchecks, migration order).
- YAML validation: **13 files** parsed clean (`scripts/validate_manifests.py`).
- Benchmark (in-process, not network): 1,000 health requests in
  3.77 s = **266 req/s, 3.77 ms/req** (`scripts/benchmark.py`).

Not re-verified on that date: no Kubernetes cluster, Docker daemon,
Helm or Terraform binary was available in the environment, so
`kubectl apply`, `docker build`, `helm lint` and `terraform fmt` are
not claimed as checked locally. CI runs the tests, the YAML
validation and the Docker build on every push.

## Trade-offs

- In-memory repository for tests vs a real database in Compose/production:
  fast, hermetic tests, at the cost of one interface to keep honest.
- Hand-rolled Prometheus text metrics instead of a client library: zero
  extra dependency, but no histograms or labels yet.
- Raw manifests **and** a Helm chart: duplication, but it shows both the
  plain Kubernetes objects and the templated form teams actually ship.
- Terraform covers VPC, RDS PostgreSQL and ElastiCache Redis only; the
  EKS cluster itself is assumed to exist, which keeps the state small.

## Failure modes

- **Database down**: `/health` still passes (no restart loop), writes
  fail, readiness should be tightened to check the database before
  production traffic depends on it.
- **Redis down**: cache misses fall through to PostgreSQL; latency
  rises, correctness holds.
- **Bad deploy**: rolling update with `maxUnavailable: 0` and readiness
  probes keeps old pods serving until new pods are ready.
- **Traffic spike**: HPA adds pods to 12; beyond that, requests queue at
  the ingress and the next lever is raising limits, not replicas.
- **Secret committed by mistake**: `k8s/secret.yaml` is gitignored and
  only `secret.example.yaml` with placeholder values is in the repo.

## Configuration

Environment variables only; nothing is baked into the image.
`.env.example` lists every variable with local-development values:
`SERVICE_NAME`, `ENVIRONMENT`, `DATABASE_URL`, `REDIS_URL`,
`LOG_LEVEL`, `PORT`, `RATE_LIMIT_CAPACITY`,
`RATE_LIMIT_REFILL_PER_SECOND`, `IDEMPOTENCY_TTL_SECONDS` and
`IDEMPOTENCY_MAX_ENTRIES`. In Kubernetes the plain values come from a
ConfigMap and the connection strings from a Secret — see
[SECURITY.md](SECURITY.md). Copy `.env.example` to `.env` for local
runs; `.env` is gitignored.

## Layout

```
app/            FastAPI service (config, store, metrics, routes)
tests/          API tests + manifest tests
db/migrations/  ordered SQL migrations
k8s/            namespace, config, deployment, service, ingress, HPA, PDB
helm/           chart with the same objects, templated
terraform/      VPC, private subnets, RDS PostgreSQL, ElastiCache Redis
.github/        CI: tests, YAML validation, Docker build
docs/           architecture, failure modes and operations notes
```

MIT License. Built by Madicherla Kanthi Kiran.

## Free-tier profile

Settings and checks for running on zero-cost hosting (one small
instance, bounded cache, ETag/304 support) — see
[docs/FREE_TIER.md](docs/FREE_TIER.md).

