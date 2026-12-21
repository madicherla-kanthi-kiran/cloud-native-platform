# Contributing

- Python 3.10+ for the service and tests. Install dev dependencies
  with `pip install -r requirements-dev.txt`, then run `make test`
  and `make validate` before proposing a change.
- Keep the application small and the platform honest: a manifest
  change should come with a manifest test (`tests/test_manifests.py`)
  or a validation rule, not just a YAML edit.
- New endpoints need API tests, including the failure case (bad
  input, missing item), not only the happy path.
- Database changes are new numbered files in `db/migrations/`. Never
  edit an applied migration.
- Secrets never go in git: update `k8s/secret.example.yaml` and
  `.env.example` with placeholders only.
- Quote measured numbers from `scripts/benchmark.py` when claiming a
  performance change, and say what machine they came from.
