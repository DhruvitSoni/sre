# Runbook: ErrorBudgetBurnFast / ErrorBudgetBurnSlow

**Severity:** critical (fast) / warning (slow)
**SLO:** 99.5% of requests return non-5xx over 30 days (error budget 0.5%)

## What it means
- **Fast burn (14.4x):** at this rate 2% of the monthly budget is gone in 1 hour. Users are affected now.
- **Slow burn (6x):** 5% of the budget gone in 6 hours. Not urgent, but it will exhaust the budget.

## Triage (first 5 minutes)
1. Open Grafana → **Orders API - SLO & RED**. Check *Request rate by status* and *Requests by route*: is it one route or all?
2. Was there a deploy? `helm history orders-api -n orders` or the GitHub Actions run list.
3. Check error logs in the dashboard's Loki panel, or in Explore:
   `{service="orders-api"} | json | status >= 500`
4. Check dependencies and the platform: `kubectl -n orders get pods`, `kubectl -n orders describe pod <pod>`, node pressure.
5. Locally: is chaos on? `curl localhost:8000/admin/chaos`

## Mitigate
- Bad deploy → roll back: `helm rollback orders-api -n orders` (or revert the commit if using Argo CD).
- Pods crash-looping / OOMKilled → raise memory limits in `values.yaml`, then investigate the leak.
- Traffic spike → check the HPA: `kubectl -n orders get hpa`; raise `maxReplicas` if CPU-bound.

## After the incident
- Write a blameless postmortem (template in `docs/postmortem-template.md`).
- If the budget is exhausted, freeze feature releases until it recovers (see `docs/slo.md`).
