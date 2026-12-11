# Runbook: HighLatencyP95

**Severity:** warning — p95 latency above 500ms for 5 minutes.

## Triage
1. Grafana → *Latency p50 / p95 / p99*. If only p99 is high, it's a tail problem (GC, a slow dependency, a noisy neighbour).
2. *In-flight requests* rising with latency → saturation. Check CPU throttling:
   `rate(container_cpu_cfs_throttled_periods_total{namespace="orders"}[5m])`
3. Check `kubectl -n orders top pods` and HPA status.
4. Locally: `curl localhost:8000/admin/chaos` — is extra latency injected?

## Mitigate
- Scale out: `kubectl -n orders scale deploy/orders-api --replicas=4` (temporary; fix HPA after).
- CPU throttled → raise CPU requests, or remove the CPU limit.
- Recent deploy → roll back with `helm rollback orders-api -n orders`.
