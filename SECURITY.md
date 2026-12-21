# Security

## Defaults in this repository

- The container runs as a non-root user (uid 10001) with a read-only
  root filesystem in Compose, all Linux capabilities dropped in the
  Kubernetes manifests, and `no-new-privileges` in Compose.
- Configuration comes from environment variables. Plain values live in
  a ConfigMap; `DATABASE_URL` and `REDIS_URL` belong in a Secret.
  Only `k8s/secret.example.yaml` with placeholder values is committed;
  `k8s/secret.yaml` and `.env` are gitignored. Copy `.env.example`
  for local runs and never commit a filled-in copy.
- The local Compose stack uses throwaway development credentials for
  PostgreSQL. They are for a laptop only; production credentials come
  from the Secret / cloud secret manager, and the RDS instance in
  `terraform/` is encrypted and reachable only inside the VPC.
- Input is validated at the API boundary (name length, quantity
  bounds, list limit 1-500); blank item names are rejected.

## Known limits

- The API itself has no authentication, rate limiting or TLS. In
  production it sits behind the Ingress, which is where TLS
  termination, auth and rate limits belong. Do not expose the pod
  port directly.
- `/metrics` is unauthenticated, like most Prometheus endpoints;
  scrape it from inside the cluster only.

## Reporting a problem

Open a GitHub issue with a minimal reproduction. Do not paste real
connection strings, secrets or cluster details into an issue.
