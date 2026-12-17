# Architecture notes

Request path: Ingress -> Service -> pod. Each pod is stateless; all state
lives in PostgreSQL (truth) and Redis (cache). That is what makes the HPA
and rolling updates safe: any pod can serve any request, and pods can be
added or removed without coordination.

Observability: every response carries `X-Request-ID` and
`X-Response-Time-ms`; `/metrics` exposes request/error counters, average
latency, item count and uptime in Prometheus text format, and the pod
template carries scrape annotations.
