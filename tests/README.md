# Foundation tests

- `uv run pytest -m "not integration"`: local contracts, liveness, mock AI, dependency failure handling.
- `uv run pytest -m integration`: real orchestrator HTTP calls, simulator reachability, real Postgres `SELECT 1`.
- Integration tests deliberately fail if the stack is missing; they do not silently skip connectivity.
- Override `TEST_ORCHESTRATOR_URL` and `TEST_DATABASE_URL` for other local ports.
- All fixtures are synthetic. No remote model, Databricks, payer, email, or SMS call is made.
