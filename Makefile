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
	npm run format:check
test:
	uv run --locked pytest -m "not integration"
integration:
	uv run --locked pytest -m integration
up:
	docker compose up --build
down:
	docker compose down
