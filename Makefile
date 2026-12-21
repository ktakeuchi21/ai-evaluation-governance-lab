.PHONY: setup check test integration up down
setup:
	uv sync --locked
	npm ci
check:
	uv run --locked ruff check .
	uv run --locked ruff format --check .
	uv run --locked mypy
	npm run lint
	npm run typecheck
	npm run typecheck:tests
	npm run format:check
test:
	uv run --locked pytest -m "not integration"
integration:
	uv run --locked pytest -m integration
up:
	docker compose up --build
down:
	docker compose down

.PHONY: migrate seed data-status reset
migrate:
	docker compose exec -T orchestrator python scripts/manage_data.py migrate
seed:
	docker compose exec -T orchestrator python scripts/manage_data.py seed
data-status:
	docker compose exec -T orchestrator python scripts/manage_data.py status
reset:
	docker compose exec -T orchestrator python scripts/manage_data.py reset $(RESET_FLAGS)

.PHONY: browser-test
browser-test:
	uv run --locked python -m scripts.browser_tests

.PHONY: foundry-check foundry-preview foundry-run
FOUNDRY_UV ?= $(if $(wildcard .tools/bin/uv),.tools/bin/uv,uv)
FOUNDRY_FLAGS ?= --limit 1 --variant grounded
FOUNDRY_ENV = $(if $(wildcard .env.foundry),--env-file .env.foundry,)
foundry-check:
	$(FOUNDRY_UV) run --locked $(FOUNDRY_ENV) python -m scripts.foundry_demo
foundry-preview:
	$(FOUNDRY_UV) run --locked $(FOUNDRY_ENV) python -m scripts.foundry_demo --preview $(FOUNDRY_FLAGS)
foundry-run:
	$(FOUNDRY_UV) run --locked --env-file .env.foundry python -m scripts.foundry_demo --live $(FOUNDRY_FLAGS)

.PHONY: eval-start eval-start-live
# Recorded results and persisted reviews work without an Azure account or Docker.
eval-start:
	$(FOUNDRY_UV) run --locked python -m uvicorn evaluation.api:app --host 127.0.0.1 --port 8005
# Explicit opt-in only enables the Run evaluation button; startup makes no model calls.
eval-start-live:
	EVALUATION_ENABLE_LIVE=1 EVALUATION_PRICE_PROFILE=gpt5mini-2025-08-07-westus3 $(FOUNDRY_UV) run --locked --env-file .env.foundry python -m uvicorn evaluation.api:app --host 127.0.0.1 --port 8005
