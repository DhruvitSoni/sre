# Orders API - Service Level Objectives

| SLI | Definition | SLO (30-day window) |
|---|---|---|
| Availability | Share of requests that are not HTTP 5xx | 99.5% |
| Latency | p95 of request duration | < 500 ms |

**Error budget:** 0.5% of requests per 30 days. At 1M requests a month, that's 5,000 failed requests.

## Alerting policy (multi-window, multi-burn-rate)
| Alert | Long window | Short window | Burn rate | Budget used | Action |
|---|---|---|---|---|---|
| ErrorBudgetBurnFast | 1h | 5m | 14.4x | 2% in 1h | Page on-call |
| ErrorBudgetBurnSlow | 6h | 30m | 6x | 5% in 6h | Ticket |

The short window makes the alert reset quickly once the problem is fixed.

## Error budget policy
- Budget > 50%: ship normally.
- Budget 0–50%: releases need a rollback plan; prioritise reliability fixes.
- Budget exhausted: feature freeze until the 30-day ratio is back above 99.5%; postmortem required.
