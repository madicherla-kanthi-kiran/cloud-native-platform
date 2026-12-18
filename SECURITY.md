# Security Policy

## Reporting a Vulnerability
Please report suspected vulnerabilities privately via GitHub Security Advisories or email `rockingkanthi12345@gmail.com` with reproduction details before public disclosure.

## Built-In Security Controls
- **Non-Root Container Hardening**: Kubernetes manifests & Docker configuration enforce non-root user (`uid 10001`), read-only root filesystem, and dropped capabilities (`ALL`).
- **Secret Hygiene**: Live secrets are excluded via `.gitignore`; only placeholder templates (`k8s/secret.example.yaml`, `.env.example`) are committed.
- **Input & Probe Isolation**: Strict Pydantic validation on API payloads and separated `/health` vs `/ready` endpoints prevent cascading restarts or noisy failure leaks.
