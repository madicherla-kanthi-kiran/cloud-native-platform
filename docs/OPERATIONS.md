# Operations

- Deploy: build image, push with a version tag, update the tag in
  `k8s/deployment.yaml` or Helm values, apply. Watch readiness before
  the old ReplicaSet drains.
- Rollback: `kubectl rollout undo deployment/platform-api -n platform`.
- Migrations: add a new numbered file in `db/migrations/`; never edit an
  applied migration. Apply before deploying code that needs the schema.
- Secrets: fill `k8s/secret.yaml` from the example, keep it out of git,
  rotate by updating the Secret and restarting pods.
- Alerts worth having: 5xx rate from `http_errors_total`, p95 latency,
  HPA at max replicas, RDS storage and connections.
