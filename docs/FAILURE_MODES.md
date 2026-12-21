# Failure modes

What breaks, what the user sees, and what limits the damage.

- **Database down.** `/health` still passes, so pods are not
  restarted into a loop; writes fail and reads that miss the cache
  fail. Readiness does not yet check the database, so traffic keeps
  arriving and erroring instead of being held at the ingress.
  Tightening `/ready` to check PostgreSQL is the known next step
  before production traffic depends on it.
- **Redis down.** Cache misses fall through to PostgreSQL. Latency
  rises, correctness holds. Nothing in the request path treats Redis
  as a source of truth.
- **Bad deploy.** Rolling update with `maxUnavailable: 0` and
  readiness probes keeps old pods serving until new pods are ready.
  A build that never becomes ready stalls the rollout instead of
  taking the service down; roll back with
  `kubectl rollout undo deployment/platform-api -n platform`.
- **Traffic spike.** The HPA adds pods up to 12. Beyond that,
  requests queue at the ingress; the next lever is raising resource
  limits or the replica ceiling, not more replicas of the same size.
- **Pod killed / node drain.** The PodDisruptionBudget keeps at
  least 2 pods during voluntary disruptions. In-flight requests on a
  killed pod fail; clients should retry idempotent reads, and item
  creation is not idempotent, so a retried POST can create a
  duplicate.
- **Secret committed by mistake.** `k8s/secret.yaml` and `.env` are
  gitignored and only placeholder examples are in the repo. If a
  real secret lands in git anyway, rotate it first and rewrite
  history second; the value must be treated as public from the
  moment it was pushed.
- **Migration applied out of order or edited after applying.**
  Migrations are numbered and append-only. Editing an applied file
  makes environments diverge silently; add a new file instead.
- **Metrics reset on restart.** Counters are in-process, so a pod
  restart zeroes them. Prometheus `rate()` handles counter resets,
  but totals across restarts are not meaningful.
