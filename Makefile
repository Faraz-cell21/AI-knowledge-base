# Development shortcuts. Run `make` or `make help` to list them.

BACKEND_DIR := backend
FRONTEND_DIR := frontend
VENV_BIN := .venv/bin

PYTHON ?= python3.13
API_HOST ?= 127.0.0.1
API_PORT ?= 8000

COMPOSE := docker compose

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# --------------------------------------------------------------------------- #
# Setup
# --------------------------------------------------------------------------- #

.PHONY: setup
setup: env ## Install backend and frontend dependencies
	cd $(BACKEND_DIR) && test -d .venv || $(PYTHON) -m venv .venv
	cd $(BACKEND_DIR) && $(VENV_BIN)/pip install 'torch>=2.8,<3' \
		--index-url https://download.pytorch.org/whl/cpu
	cd $(BACKEND_DIR) && $(VENV_BIN)/pip install -r requirements-dev.txt
	cd $(FRONTEND_DIR) && bun install

.PHONY: env
env: ## Create .env files from the examples if they are missing
	@test -f .env || (cp .env.example .env && echo "Created .env, edit it before running")
	@test -f $(FRONTEND_DIR)/.env.local || \
		(cp $(FRONTEND_DIR)/.env.example $(FRONTEND_DIR)/.env.local && \
		echo "Created $(FRONTEND_DIR)/.env.local")

# --------------------------------------------------------------------------- #
# Run
# --------------------------------------------------------------------------- #

.PHONY: dev
dev: db ## Start Postgres, Redis and Qdrant, then run the app and worker
	$(COMPOSE) up -d --wait redis qdrant
	@$(MAKE) --no-print-directory migrate
	@$(MAKE) --no-print-directory -j3 backend worker frontend

.PHONY: backend
backend: ## Run the FastAPI server with auto-reload
	cd $(BACKEND_DIR) && $(VENV_BIN)/uvicorn app.main:app --reload \
		--host $(API_HOST) --port $(API_PORT)

.PHONY: worker
worker: ## Run the Celery ingestion worker with its scheduler (needs Redis)
	cd $(BACKEND_DIR) && $(VENV_BIN)/celery -A app.workers.ingestion:celery_app worker \
		--beat --loglevel=INFO --concurrency=1 \
		--schedule ../storage/temporary/celerybeat-schedule

.PHONY: embedding-model
embedding-model: ## Download and cache the local embedding model
	cd $(BACKEND_DIR) && $(VENV_BIN)/python -c \
		'from app.services.embeddings import load_embedding_model; load_embedding_model()'

.PHONY: reranker-model
reranker-model: ## Download and cache the local cross-encoder
	cd $(BACKEND_DIR) && $(VENV_BIN)/python -c \
		'from app.services.reranking import load_reranker; load_reranker(local_files_only=False)'

.PHONY: frontend
frontend: ## Run the Vite dev server
	cd $(FRONTEND_DIR) && bun run dev

# --------------------------------------------------------------------------- #
# Database
# --------------------------------------------------------------------------- #

.PHONY: db
db: ## Start Postgres and wait until it is healthy
	$(COMPOSE) up -d --wait postgres
	@$(COMPOSE) port postgres 5432 >/dev/null 2>&1 || { \
		echo "Postgres container is running but its port is not published."; \
		echo "Another service is probably using POSTGRES_PORT on the host;"; \
		echo "stop it or change POSTGRES_PORT and DATABASE_URL in .env."; \
		exit 1; }

.PHONY: db-stop
db-stop: ## Stop Postgres (data is kept)
	$(COMPOSE) stop postgres

.PHONY: db-logs
db-logs: ## Follow Postgres logs
	$(COMPOSE) logs -f postgres

.PHONY: db-shell
db-shell: ## Open psql inside the Postgres container
	$(COMPOSE) exec postgres sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

.PHONY: db-reset
db-reset: ## Delete local PostgreSQL and Qdrant data, then migrate
	@read -p "This deletes all local PostgreSQL and Qdrant data. Continue? [y/N] " answer && \
		[ "$$answer" = "y" ] || [ "$$answer" = "Y" ]
	$(COMPOSE) down -v
	@$(MAKE) --no-print-directory db migrate

.PHONY: migrate
migrate: ## Apply all pending migrations
	cd $(BACKEND_DIR) && $(VENV_BIN)/alembic upgrade head

.PHONY: migration
migration: ## Generate a migration: make migration m="add users table"
	@test -n "$(m)" || (echo 'Usage: make migration m="describe the change"' && exit 1)
	cd $(BACKEND_DIR) && $(VENV_BIN)/alembic revision --autogenerate -m "$(m)"

.PHONY: down
down: ## Stop and remove all containers (data is kept)
	$(COMPOSE) down

# --------------------------------------------------------------------------- #
# Quality
# --------------------------------------------------------------------------- #

.PHONY: test
test: ## Run backend tests
	cd $(BACKEND_DIR) && $(VENV_BIN)/pytest

.PHONY: lint
lint: ## Lint backend and frontend
	cd $(BACKEND_DIR) && $(VENV_BIN)/ruff check . && $(VENV_BIN)/ruff format --check .
	cd $(FRONTEND_DIR) && bun run lint

.PHONY: format
format: ## Auto-fix and format backend code
	cd $(BACKEND_DIR) && $(VENV_BIN)/ruff check --fix . && $(VENV_BIN)/ruff format .
