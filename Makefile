.PHONY: up down logs test lint load chaos-errors chaos-latency chaos-off tf-validate helm-lint

up:            ## Start the local stack
	docker compose up -d --build

down:          ## Stop and remove the local stack
	docker compose down -v

logs:
	docker compose logs -f orders-api

test:          ## Run unit tests with coverage
	cd app && pip install -q -r requirements-dev.txt && pytest --cov=app

lint:
	cd app && ruff check .

load:          ## Run the k6 load test against the local stack
	docker compose --profile load run --rm k6

chaos-errors:  ## Make 20% of requests fail -> ErrorBudgetBurnFast fires
	curl -s -X POST localhost:8000/admin/chaos -H 'Content-Type: application/json' -d '{"error_rate":0.2}'

chaos-latency: ## Add ~800ms latency -> HighLatencyP95 fires
	curl -s -X POST localhost:8000/admin/chaos -H 'Content-Type: application/json' -d '{"latency_ms":800}'

chaos-off:
	curl -s -X POST localhost:8000/admin/chaos -H 'Content-Type: application/json' -d '{"error_rate":0,"latency_ms":0}'

tf-validate:
	cd terraform && terraform fmt -check && terraform init -backend=false && terraform validate

helm-lint:
	helm lint helm/orders-api && helm template test helm/orders-api > /dev/null
