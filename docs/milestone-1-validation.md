> Historical foundation evidence. Use the current README and validation record for Milestone 2 commands.

# Milestone 1 validation

Validated locally on Apple Silicon macOS with Python 3.13.15 and Node.js 24.20.0.

## Passed

- 17 local pytest contract/unit tests: service startup and health, synthetic endpoints,
  log-only messages, deterministic/structured mock provider, dependency failures, and
  truthful/redacted integration status.
- 2 live integration tests against five separate FastAPI processes and a disposable
  PostgreSQL 18.6 instance: real database connectivity and HTTP simulator reachability.
- Live smoke requests to all four placeholder domain endpoints.
- Ruff lint/format and strict mypy (23 Python source files).
- ESLint, strict TypeScript, and Prettier.
- Next.js production build using Webpack, production server startup, all five page routes,
  a dashboard showing actual healthy dependencies, and the unavailable-backend state.
- The documented root `npm run dev -- --port <port>` command starts successfully.
- Python lockfile consistency and frontend generated OpenAPI types.
- Source distributions and wheels build successfully for all seven Python packages.
- Standalone official Compose CLI 5.5.1 validates the configuration: six services,
  dependency ordering, health checks, and loopback-only published ports.
- Registry manifests confirm native `linux/arm64` and `linux/amd64` variants for
  `python:3.13-slim-bookworm`, `postgres:17-bookworm`, and
  `ghcr.io/astral-sh/uv:0.12.14`.

The earlier temporary native database and service processes were stopped and removed.
Development dependencies remain installed in ignored local directories.

## Container validation — 2026-09-15

- Docker Desktop is now installed and running (Engine 29.8.0, Compose 5.5.1).
- `docker compose up --build --wait --wait-timeout 180` succeeded.
- All five API images built, and all six containers report healthy.
- The orchestrator container reports native `aarch64`; PostgreSQL reports version 17.11.
- Both live integration tests passed against the Compose stack, including a direct
  PostgreSQL connection and orchestrator-to-simulator HTTP checks.
- The frontend at `http://127.0.0.1:3000/` displays the connected PostgreSQL database
  and live service status. Aggregate system status is healthy.
- AI remains a local mock. Databricks and MLflow are disabled as intended.

The container runtime portion of the milestone is now verified. The Compose services
and frontend were left running for local use.

## Remote CI

GitHub Actions is configured to run full image builds, Compose startup, integration tests,
lint/types, and the frontend build. The workflow has not run remotely because this local
repository has not been pushed or published.

To repeat container verification from the repository root:

```bash
docker compose up --build --wait
uv sync --locked
uv run --locked pytest -m integration
docker compose down
```

The final command preserves the local database volume.

## Non-blocking compatibility notes

- Next.js uses its supported Webpack option because Turbopack's CSS subprocess was blocked
  from opening an internal port in the setup environment.
- ESLint is pinned to 9.39.5 for compatibility with the bundled React rule plugin.
- The installed Starlette test client emits two upstream deprecation warnings about
  HTTPX and an AnyIO alias; tests pass. No warnings are suppressed.
- The local macOS environment marked virtualenv `.pth` import files as hidden.
  Clearing that flag restored editable workspace imports before the passing integration
  run. If local tests report missing workspace packages, run
  `chflags nohidden .venv/lib/python3.13/site-packages/*.pth` before retrying.
  Container imports are unaffected.

No paid model request, Databricks connection, evaluation, or prior-authorization execution
was performed or implemented.
