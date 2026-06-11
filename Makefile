# AgentOps Monitor — common tasks. Run `make help` for the list.
.DEFAULT_GOAL := help
PY ?= python

.PHONY: help install install-optional seed demo api dashboard test docker clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: ## Install core dependencies (offline, no keys)
	pip install -r requirements.txt

install-optional: ## Install optional real-provider deps (Groq/Featherless)
	pip install -r requirements-optional.txt

seed: ## Generate ~220 sample trace spans
	$(PY) scripts/seed_traces.py --reset --count 220

demo: ## Run the offline instrumented demo agent
	$(PY) scripts/run_demo_agent.py "Summarize today's CVS call-center tickets"

api: ## Run the FastAPI service (http://127.0.0.1:8000/docs)
	uvicorn agentops.api:app --reload --app-dir src

dashboard: ## Run the Streamlit dashboard
	streamlit run app/dashboard.py

test: ## Run the test suite (44 tests)
	TMPDIR=/tmp pytest -q

docker: ## Build and run via docker-compose
	docker compose up --build

clean: ## Remove caches and local runtime data
	rm -rf .pytest_cache **/__pycache__ src/**/__pycache__ data/traces.jsonl
