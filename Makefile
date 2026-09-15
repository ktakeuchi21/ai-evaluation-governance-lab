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
