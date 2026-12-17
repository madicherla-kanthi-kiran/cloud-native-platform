# Cloud Native Platform

A small FastAPI service packaged the way it would run in production:
Docker, Docker Compose with PostgreSQL and Redis, Kubernetes manifests,
a Helm chart, Terraform for the AWS data layer, SQL migrations, CI, and
Prometheus-style metrics. The application code stays deliberately small;
the point of the project is the platform around it.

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
- **Local store**: tests and local runs use a thread-safe in-memory
  repository behind the same interface the PostgreSQL layer uses, so the
  test suite needs no external services. Schema lives in
  `db/migrations/` and is applied by Compose on first boot.

## Run it

```bash
pip install -r requirements-dev.txt
make test          # 12 tests
make run           # http://localhost:8000/docs
docker compose up --build   # api + postgres + redis
kubectl apply -k k8s/       # needs a cluster and the secret filled in
helm install platform helm/cloud-native-platform
```

## Measured locally

- Tests: **12 passed** (API lifecycle, validation, metrics format, and
  manifest checks: probes, resources, HPA bounds, ingress routing,
  Compose healthchecks, migration order).
- YAML validation: **13 files** parsed clean (`scripts/validate_manifests.py`).
- Helm: `helm lint` clean, template renders ConfigMap, Service,
  Deployment, HPA and Ingress.
- Terraform: `terraform fmt -check` clean.
- Benchmark (in-process, not network): 1,000 health requests at
  **263 req/s, 3.80 ms/req** on the development machine.

Not verified here: no Kubernetes cluster or Docker daemon was available
in the build environment, so `kubectl apply` and `docker build` run in
CI instead of being claimed as checked locally.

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

## Layout

```
app/            FastAPI service (config, store, metrics, routes)
tests/          API tests + manifest tests
db/migrations/  ordered SQL migrations
k8s/            namespace, config, deployment, service, ingress, HPA, PDB
helm/           chart with the same objects, templated
terraform/      VPC, private subnets, RDS PostgreSQL, ElastiCache Redis
.github/        CI: tests, YAML validation, Docker build
docs/           architecture and operations notes
```

MIT License. Built by Madicherla Kanthi Kiran.
