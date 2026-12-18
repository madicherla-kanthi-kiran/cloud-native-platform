# Contributing to Cloud Native Platform

## Development Workflow
1. Fork or branch off `main` (`git checkout -b feat/short-name`).
2. Install dependencies (`pip install -r requirements-dev.txt`).
3. Keep live secrets out of version control (`k8s/secret.example.yaml` only).
4. Run verification checks before opening a PR:
   ```bash
   python -m pytest -v
   python scripts/validate_manifests.py
   ```
