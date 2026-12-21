# Roadmap

FastAPI service with health, readiness and metrics endpoints, packaged for
Docker Compose, Kubernetes, Helm and Terraform. 20 tests, CI on GitHub
Actions.

## Now
- Contract tests for the health, readiness and metrics endpoints.
- `terraform validate` and Helm lint checks in CI.

## Next
- Load test with published latency/throughput numbers and the machine
  they were measured on.
- Database migration rollback drill documented in docs/.

## Later
- Blue/green or canary deployment example for the Kubernetes manifests.
- Cost estimate for running the stack on a small cloud instance.

## Not planned
- Adding services the API does not need just to fill the diagram.
