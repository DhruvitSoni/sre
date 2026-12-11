# Runbook: TargetDown

**Severity:** critical — Prometheus can't scrape a target for 1 minute.

## Triage
1. Which job? The alert label `job` tells you (orders-api, node, alertmanager...).
2. Kubernetes: `kubectl -n orders get pods -o wide` → look for CrashLoopBackOff, Pending, OOMKilled.
3. `kubectl -n orders logs deploy/orders-api --previous` for the last crash.
4. `kubectl -n orders get events --sort-by=.lastTimestamp | tail -20`
5. Docker Compose: `docker compose ps` and `docker compose logs orders-api`.

## Mitigate
- Crash after deploy → `helm rollback orders-api -n orders`.
- Pending pods → node capacity; check the node group / cluster autoscaler, Spot interruptions.
- Only the scrape is broken (app serves traffic) → check the ServiceMonitor labels and the Service port name `http`.
