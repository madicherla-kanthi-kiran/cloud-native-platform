# Free deployment: cloud-native-platform

A FastAPI service (`app/main.py`) with `GET /health` (liveness),
`GET /ready` (readiness), `GET /metrics` and `/api/v1/items`, plus
Kubernetes, Helm and Terraform manifests for real clusters.

## Recommended free route: Render (Docker)

`render.yaml` at the root is a ready Blueprint (free plan, Docker runtime,
health check on `/health`). `/health` is the right probe for a host: it
never depends on downstream services. Use `/ready` for load-balancer /
Kubernetes readiness, as the manifests already do.

```bash
docker build -t cloud-native-platform .
docker run --rm -p 8000:8000 cloud-native-platform
python scripts/health_check.py --url http://127.0.0.1:8000/health
python scripts/health_check.py --url http://127.0.0.1:8000/ready
```

## Dockerfile check (existing `Dockerfile`, verified by reading)

Good: multi-stage build, non-root `appuser`, `HEALTHCHECK`, binds
`0.0.0.0:${PORT}`. The health check reads `$PORT` (hosts such as Render
inject a port that is typically not 8000), workers default to
`${WEB_CONCURRENCY:-1}` for small free instances, and `.dockerignore`
excludes `.env` / `.env.*` (keeping `!.env.example`) so a local env file
can never enter an image.

## Host suitability

| Host | Fit | Why |
| --- | --- | --- |
| Render free (Docker) | Yes, demo-grade | Container + `PORT` + health path |
| Vercel / Netlify / Cloudflare Pages | Static only | Frontend/docs only; not this FastAPI process |
| Kubernetes (k3s/kind locally, managed later) | Yes | `k8s/`, `helm/`, `terraform/` already describe it; managed clusters are not free-tier |
| Own VPS | Yes | Docker or Compose (`docker-compose.yml`) behind a proxy |

## State and secrets

- The item store is in-memory: free-tier spin-down/restart empties it.
  `db/migrations/` shows the intended durable shape; wiring a real
  database is a separate step, and free databases expire (see limits).
- Configuration is via environment (`.env.example` lists names only).
  Real values belong in the host's environment settings, never in git,
  images, or `k8s/secret.yaml` (only `secret.example.yaml` is committed).

## GitHub Actions

- Existing CI (`.github/workflows/ci.yml`) already runs the test suite on push
  and pull request with read-only permissions. Deployment is deliberately
  **not** automatic: a green test run should not silently publish anything.
- `deploy/examples/github-actions-deploy.yml.example` is a manual
  (`workflow_dispatch`) skeleton: it runs tests, then probes the deployed URL
  with `scripts/health_check.py`. Copy it to `.github/workflows/deploy.yml`
  only after the hosting account exists.
- Provider tokens, if ever needed, go in GitHub **Actions secrets**
  (Settings -> Secrets and variables -> Actions) and are referenced as
  `${{ secrets.NAME }}`. Never commit a token, and never echo one in a step.
- Prefer the host's own Git integration (Vercel/Netlify/Cloudflare Pages/
  Render auto-deploy from the repo) over storing deploy tokens in Actions.

## Truthful free-tier limits (checked December 2026; providers change these)

Free tiers are for demos and personal projects, not production SLAs. Always
re-check the provider's current pricing/limits page before relying on a number.

- **Render (free web service):** spins down after ~15 minutes without inbound
  traffic and takes about a minute to wake; the filesystem is ephemeral (local
  files and in-memory state are lost on spin-down/restart/redeploy); free
  instance hours are capped per workspace per month. Render's own FAQ:
  https://render.com/docs/faq
- **Vercel (Hobby):** free for personal, non-commercial use only; monthly
  transfer/request/function allowances apply and exceeding them pauses the
  feature rather than billing you.
- **Netlify (free):** usage is metered in credits (deploys, bandwidth and
  requests all draw from the same pool); when credits run out, sites pause
  until the next cycle.
- **Cloudflare Pages (free):** static asset requests are free and unmetered;
  limits sit on builds per month, files per site, max file size, and any
  server-side Functions usage.
- **GitHub Actions (free for public repos):** standard runners are free for
  public repositories; private repos have a monthly minutes allowance. Keep
  jobs short, cache where useful, and never print secrets in logs.

No free tier here gives backups, uptime guarantees, or support. Anything that
must survive a restart belongs in a real database/object store, and anything
private needs authentication in front of it first.
