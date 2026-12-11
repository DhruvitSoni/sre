# SRE Platform: Orders API on AWS EKS with full observability

An end-to-end DevOps / SRE project: a Python microservice instrumented with Prometheus metrics, deployed by a secure CI/CD pipeline to Amazon EKS (provisioned with Terraform), monitored with Prometheus, Grafana, Loki and Alertmanager against a defined **SLO**, with runbooks and chaos testing to prove the alerts work.

## Architecture

```mermaid
flowchart LR
  dev[Developer] -->|git push| gh[GitHub]
  gh --> ci[GitHub Actions<br/>lint · test · Trivy · Gitleaks · SonarQube]
  ci -->|OIDC, no keys| ecr[(Amazon ECR)]
  ci -->|helm upgrade / Argo CD| eks
  tf[Terraform] -->|VPC · EKS · ECR · IAM| aws[(AWS ca-central-1)]
  subgraph eks[Amazon EKS]
    app[orders-api pods<br/>HPA · PDB · probes]
    prom[Prometheus] -->|scrape /metrics| app
    prom --> am[Alertmanager] --> slack[Slack / PagerDuty]
    graf[Grafana] --> prom
    graf --> loki[Loki]
  end
```

## Tools used

| Area | Tools |
|---|---|
| Application | Python, Flask, Gunicorn, structured JSON logs |
| Containers | Docker (multi-stage, non-root), Docker Compose |
| Orchestration | Kubernetes (Amazon EKS), Helm, HPA, PodDisruptionBudget, ServiceMonitor |
| Infrastructure as Code | Terraform (VPC, EKS, ECR, IAM OIDC), S3 remote state with locking |
| Configuration management | Ansible (bootstraps a VM and runs the stack) |
| CI/CD | GitHub Actions, manual approval gate, Helm rollback on failure |
| GitOps | Argo CD |
| Security | Trivy (deps, IaC, image), Gitleaks, SonarQube, Checkov, OIDC least-privilege IAM |
| Metrics | Prometheus, recording rules, node-exporter |
| Dashboards | Grafana (provisioned as code) |
| Logs | Loki + Grafana Alloy |
| Alerting | Alertmanager, multi-window burn-rate SLO alerts, inhibition rules |
| Reliability | SLOs and error budget policy, runbooks, postmortem template, chaos injection, k6 load tests |

## Run it locally (about 5 minutes)

Requirements: Docker with Compose, `make`, `curl`.

```bash
make up            # build and start everything
```

| What | URL |
|---|---|
| Orders API | http://localhost:8000 |
| Grafana (admin / admin) | http://localhost:3000 → *SRE Platform → Orders API - SLO & RED* |
| Prometheus | http://localhost:9090 |
| Alertmanager | http://localhost:9093 |

### Demo: break it and watch the alerts fire

```bash
make load            # k6 traffic in one terminal (or loop curl)
make chaos-errors    # 20% of requests now fail
```

Within a few minutes: the error ratio jumps in Grafana, the **burn rate** turns red, `ErrorBudgetBurnFast` goes *Pending* then *Firing* in Prometheus → Alerts, and Alertmanager receives it. Error logs show up in the Loki panel. Then:

```bash
make chaos-off       # recover and watch the alert resolve
make chaos-latency   # try the HighLatencyP95 alert
```

## Deploy to AWS

> EKS, NAT Gateway and the nodes cost money (roughly a few dollars a day). Run `terraform destroy` when done.

1. **Infrastructure**
   ```bash
   cd terraform
   cp backend.hcl.example backend.hcl        # fill in your state bucket
   cp terraform.tfvars.example terraform.tfvars
   terraform init -backend-config=backend.hcl
   terraform apply
   $(terraform output -raw configure_kubectl)
   ```
2. **Monitoring on the cluster**
   ```bash
   helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
   helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
     -n monitoring --create-namespace -f k8s/monitoring/kube-prometheus-stack-values.yaml
   kubectl -n monitoring create configmap orders-dashboard \
     --from-file=monitoring/grafana/dashboards/orders-api.json
   kubectl -n monitoring label configmap orders-dashboard grafana_dashboard=1
   ```
3. **CI/CD**: in GitHub, add secret `AWS_ROLE_ARN` (from `terraform output github_actions_role_arn`) and create a `production` environment with yourself as a required reviewer. Push to `main` → test → scan → build → approve → deploy.
4. **GitOps (optional)**: install Argo CD and `kubectl apply -f argocd/application.yaml`.

## Repository layout

```
app/                     Flask service, tests, Dockerfile
monitoring/              Prometheus rules, Alertmanager, Grafana dashboards, Alloy (logs)
helm/orders-api/         Helm chart: Deployment, Service, HPA, PDB, ServiceMonitor, PrometheusRule, Ingress
terraform/               VPC, EKS, ECR, GitHub OIDC role
.github/workflows/       CI/CD and Terraform pipelines
argocd/                  Argo CD Application
ansible/                 VM bootstrap playbook
loadtest/                k6 script with SLO thresholds
docs/                    SLOs, runbooks, postmortem template
```

## Design decisions (good interview talking points)

- **SLO-based alerting instead of static thresholds.** Multi-window burn-rate alerts page only when the error budget is really at risk, which cuts noisy alerts.
- **Route templates as metric labels** (`/api/orders/<order_id>`) keep Prometheus label cardinality low.
- **No long-lived AWS keys.** GitHub Actions assumes an IAM role via OIDC, limited to the `main` branch and `production` environment.
- **Safe rollouts:** `maxUnavailable: 0`, readiness probes, PDB, topology spread across AZs, Helm rollback on failure, and a manual approval gate.
- **Cost awareness:** Spot node group, single NAT Gateway in dev, ECR lifecycle policy, resource requests sized for the workload.
- **Hardened containers:** non-root user, read-only root filesystem, all Linux capabilities dropped, seccomp profile.
