-include .env

COMPOSE := docker compose
BACKEND := $(COMPOSE) exec backend
FRONTEND := $(COMPOSE) exec frontend

.DEFAULT_GOAL := help
.PHONY: help up down restart logs ps build migrate migration rollback migration-merge \
        test types check format psql reset-db prod prod-down

help: ## List all commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# Create .env from the template if it doesn't exist yet (never overwrites an existing .env),
# plus your user/group id so the containers can write to the code folders (see .env.example).
.env:
	cp .env.example .env
	@printf 'HOST_UID=%s\nHOST_GID=%s\n' "$$(id -u)" "$$(id -g)" >> .env
	@echo "Created .env from .env.example (HOST_UID=$$(id -u), HOST_GID=$$(id -g))"

# --- Stack ---------------------------------------------------------------------------------
up: .env ## Start everything in the background (builds images if needed)
	$(COMPOSE) up -d --build
	@printf '\n  App:      http://localhost:%s\n  API docs: http://localhost:%s/api/docs\n  Mails:    http://localhost:%s\n\n' \
		"$(or $(FRONTEND_PORT),5173)" "$(or $(BACKEND_PORT),8000)" "$(or $(MAILPIT_PORT),8025)"

down: ## Stop everything (data is kept)
	$(COMPOSE) down

restart: ## Restart backend and frontend
	$(COMPOSE) restart backend frontend

logs: ## Follow the logs of all services
	$(COMPOSE) logs -f

ps: ## Show running services
	$(COMPOSE) ps

build: ## Rebuild images (after dependency changes)
	$(COMPOSE) build

# --- Database ------------------------------------------------------------------------------
migrate: ## Apply all pending migrations
	$(BACKEND) alembic upgrade head

migration: ## Create a migration from model changes: make migration m="add alarm table"
	@test -n "$(m)" || (echo 'Usage: make migration m="what changed"' && exit 1)
	$(BACKEND) alembic revision --autogenerate -m "$(m)"

rollback: ## Undo the last migration
	$(BACKEND) alembic downgrade -1

migration-merge: ## Fix "multiple heads" after two people added migrations in parallel
	$(BACKEND) alembic merge heads -m "merge migrations"

# The db container already has the credentials from .env as environment variables.
psql: ## Open a SQL shell
	$(COMPOSE) exec db sh -c 'psql -U "$$POSTGRES_USER" "$$POSTGRES_DB"'

reset-db: ## DELETE ALL DATA and recreate the database from the migrations
	$(COMPOSE) exec db sh -c 'psql -U "$$POSTGRES_USER" -d postgres \
		-c "DROP DATABASE $$POSTGRES_DB WITH (FORCE)" -c "CREATE DATABASE $$POSTGRES_DB OWNER $$POSTGRES_USER"'
	$(BACKEND) alembic upgrade head

# --- Code ----------------------------------------------------------------------------------
test: ## Run the backend tests
	$(BACKEND) pytest

types: ## Regenerate frontend API types from the running backend
	$(FRONTEND) npm run gen:api

check: ## Type-check the frontend
	$(FRONTEND) npm run check

format: ## Format the frontend code
	$(FRONTEND) npm run format

# --- Production build ----------------------------------------------------------------------
prod: ## Run the production build on http://localhost:8080
	$(COMPOSE) -f compose.yaml -f compose.prod.yaml up -d --build

prod-down: ## Stop the production build
	$(COMPOSE) -f compose.yaml -f compose.prod.yaml down
