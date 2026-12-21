# Architecture

## Request path

```text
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

Each pod is stateless; all durable state lives in PostgreSQL and
cache state in Redis. That is what makes the HPA and rolling updates
safe: any pod can serve any request, and pods can be added or removed
without coordination.

## Liveness vs readiness

The two probes answer different questions and are kept separate on
purpose. `/health` only proves the process is up and never touches a
downstream service, so a database outage does not restart every pod
into a crash loop. `/ready` decides whether a pod receives traffic.
Rolling updates use `maxUnavailable: 0`, so old pods keep serving
until new pods pass readiness.

## Scaling and availability

- HPA scales 3 to 12 replicas on CPU (65%) and memory (75%).
- A PodDisruptionBudget keeps at least 2 pods during voluntary
  disruptions such as node drains.
- Resource requests/limits are set on the container; the HPA targets
  are percentages of requests, so the two must be changed together.

## Configuration and secrets

Environment variables only; nothing is baked into the image. Plain
values come from a ConfigMap (`SERVICE_NAME`, `ENVIRONMENT`,
`LOG_LEVEL`), connection strings from a Secret (`DATABASE_URL`,
`REDIS_URL`). `.env.example` documents the same variables for local
runs. See [../SECURITY.md](../SECURITY.md).

## Data layer

Schema lives in ordered SQL files under `db/migrations/`; Compose
applies them on first boot, and production applies them before
deploying code that needs the new schema. Tests and local runs use a
thread-safe in-memory repository behind the same interface, so the
test suite needs no external services. Terraform provisions the AWS
data layer (VPC, private subnets, encrypted RDS PostgreSQL,
ElastiCache Redis); the EKS cluster itself is assumed to exist.

## Observability

Every response carries `X-Request-ID` (echoed from the caller when
supplied, generated otherwise) and `X-Response-Time-ms`. `/metrics`
exposes request/error counters, average latency, item count and
uptime in Prometheus text format, and the pod template carries scrape
annotations. Hand-rolled metrics keep the dependency list at zero;
the cost is no histograms or labels yet.

## Failure modes

See [FAILURE_MODES.md](FAILURE_MODES.md). Day-to-day procedures are
in [OPERATIONS.md](OPERATIONS.md).
