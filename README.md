# AI Evaluation & Governance Lab

> **Personal educational and portfolio project. Synthetic data only.**
> Do not use real patient information, PHI, real payer or healthcare-system credentials,
> production healthcare integrations, or employer/client proprietary information.

A local monorepo foundation for a synthetic enterprise environment where AI agents
will eventually perform multi-step healthcare workflows through real HTTP tool calls.
The first planned use case is synthetic prior authorization.

**Milestone 1 implements the environment and contracts.** It has no prior-authorization
agent, healthcare decision logic, evaluation engine, model inference, or deployment.
It is not a clinical product, production integration, or claim of regulatory compliance.

## Architecture

```mermaid
flowchart LR
  Web["Next.js shell"] -->|HTTP status| API["FastAPI orchestrator"]
  API -->|SELECT 1| PG[("PostgreSQL")]
  API -->|HTTP health| Sim["Four separate FastAPI simulators"]
  API --> Gateway["Provider-neutral AI gateway / local mock"]
  API -. future events .-> Boundary["Disabled event sink boundary"]
  Boundary -. future export .-> Analytics["Databricks / MLflow"]
  Analytics -. future .-> Eval["Evaluation + analytics"]
```

The orchestrator owns runtime coordination. Simulators own their API contracts.
Evaluation lives outside execution. Postgres is the future operational store;
Databricks/Delta and MLflow are future analytical/tracing systems.
See [architecture](docs/architecture.md) and [decisions](docs/decisions/).

## Stack

| Area                 | Choice                                                                      |
| -------------------- | --------------------------------------------------------------------------- |
| Frontend             | Next.js 16, React 19, TypeScript, Tailwind CSS 4                            |
| Backend              | Python 3.13, FastAPI, Pydantic 2, HTTPX                                     |
| Persistence boundary | PostgreSQL, psycopg 3                                                       |
| Local services       | Docker Compose, multi-architecture Python and Postgres images               |
| Developer tools      | uv workspace + lockfile, npm workspace + lockfile                           |
| Quality              | pytest, Ruff, strict mypy/TypeScript, ESLint, Prettier, optional pre-commit |
| Future integrations  | Provider adapters, Databricks, Delta tables, MLflow                         |

No paid API key or Databricks account is needed.

## Repository

```text
.
├── apps/web/                    # Next.js App Router shell
├── services/
│   ├── orchestrator/            # Status, DB ping, configuration, event boundary
│   ├── payer-simulator/         # Synthetic eligibility placeholder
│   ├── ehr-simulator/           # Synthetic patient placeholder
│   ├── document-simulator/      # Placeholder document list
│   └── communications-simulator/ # JSON log only, no delivery
├── packages/
│   ├── shared-models/           # Shared Pydantic contracts
│   └── ai-gateway/              # Interface, settings, deterministic mock
├── evaluation/                 # Empty boundaries, described in each README
│   ├── datasets/
│   ├── evaluators/
│   ├── experiments/
│   └── notebooks/
├── databricks/                  # Proposed Delta schemas and integration plan
│   ├── schemas/
│   └── notebooks/
├── docs/                       # Architecture, ADRs, roadmap, guardrails
├── infrastructure/docker/      # Shared parameterized Python Dockerfile
├── scripts/                    # Contract export, optional host-native runner
├── tests/                      # Unit/contracts and live integration smoke tests
├── .github/workflows/ci.yml
├── docker-compose.yml
├── pyproject.toml
├── uv.lock
├── package.json
├── package-lock.json
├── .env.example
└── README.md
```

The existing workspace is the repository root; there is no redundant nested repository.
Each Python service/package has its own `pyproject.toml` and `src/` layout.
The complete file tree is in [docs/repository-tree.md](docs/repository-tree.md).

## Prerequisites

- **Docker Desktop for Apple Silicon**, installed and running, with Compose v2 supporting `--wait`.
- **Node.js 24 LTS** and npm (see `.nvmrc`).
- **uv 0.12.14** for Python development and tests; `uv sync` can provision Python 3.13.
- Free host ports: 3000, 5432, 8000–8004, or configured alternatives.

Docker is needed only for the Compose path. No Databricks account, model-provider account,
API key, or production credentials are required. See [validation](docs/validation.md)
for checks actually run in the setup environment.

## Run locally

From this repository root:

```bash
cp .env.example .env
docker compose up --build
```

In another terminal:

```bash
npm ci
npm run dev
```

Open [the dashboard](http://127.0.0.1:3000).
The requested `docker compose up` also builds missing images on the first run;
use `--build` after Python changes. The frontend runs separately for straightforward hot reload.

| Service        | Local address         | Contract                               |
| -------------- | --------------------- | -------------------------------------- |
| Orchestrator   | http://127.0.0.1:8000 | `GET /health`, `GET /system/status`    |
| Payer          | http://127.0.0.1:8001 | `POST /eligibility/check`              |
| EHR            | http://127.0.0.1:8002 | `GET /patients/{patient_id}`           |
| Documents      | http://127.0.0.1:8003 | `GET /patients/{patient_id}/documents` |
| Communications | http://127.0.0.1:8004 | `POST /messages`                       |
| PostgreSQL     | 127.0.0.1:5432        | database `lab`                         |

Each API also provides `GET /health`, `/docs`, and `/openapi.json`.
The frontend contains `/`, `/cases`, `/runs`, `/evaluations`, and `/governance`.

Example requests use only synthetic identifiers:

```bash
curl http://127.0.0.1:8000/system/status
curl http://127.0.0.1:8002/patients/syn-patient-001
curl -X POST http://127.0.0.1:8001/eligibility/check \
  -H 'Content-Type: application/json' -d '{"patient_id":"syn-patient-001"}'
curl -X POST http://127.0.0.1:8004/messages \
  -H 'Content-Type: application/json' \
  -d '{"recipient_id":"syn-provider-001","body":"Synthetic demo message"}'
```

Messages are accepted with HTTP 202 and written to service logs; `delivered` is always
`false`. They are not persisted in Postgres. Inspect them with
`docker compose logs communications-simulator`.

To stop services while preserving the database, use `docker compose down`.
**`docker compose down --volumes` deletes the local synthetic database.**

### Native Python development (optional)

With a disposable local Postgres database already available:

```bash
uv sync --locked
export DATABASE_URL='postgresql://lab:lab_local_only@127.0.0.1:5432/lab'
uv run --locked python scripts/dev_services.py
```

This starts all five APIs as separate local processes; Ctrl+C stops those processes.
It does not create a database or install a PostgreSQL server.
For one service with reload: `uv run uvicorn orchestrator.main:app --reload --port 8000`.

The root example uses **Docker DNS names**. Do not load that file unchanged for native
Python execution. Native configuration defaults use `127.0.0.1:8001–8004`;
use `DATABASE_URL` for your disposable local database.

### Parallel checkouts

Compose uses project-scoped networks/volumes and no fixed container names.
Use a different `docker compose -p lab-feature up --build` project name **and**
different host ports in that checkout's `.env` to avoid collisions.
Set `ORCHESTRATOR_URL` to the matching host port for the frontend.
Start a second frontend with `npm run dev -- --port 3001`.
Database/service URLs inside Compose still use container DNS names and port 8000.

## Environment configuration

Copy `.env.example` to ignored `.env`. Next.js loads the root file server-side;
Compose injects explicit service environment variables. No secret is exposed through
`NEXT_PUBLIC_` variables or a status response.

| Variables                                                                                    | Milestone 1 behavior                                            |
| -------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| `DATABASE_URL`                                                                               | Standard Postgres DSN; only connectivity is implemented         |
| `PAYER_SERVICE_URL`, `EHR_SERVICE_URL`, `DOCUMENT_SERVICE_URL`, `COMMUNICATIONS_SERVICE_URL` | Orchestrator's HTTP health targets                              |
| `AI_PROVIDER`, `AI_MODEL`                                                                    | Default `mock` / `mock-v1`; remote adapters are not implemented |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`, `QWEN_API_KEY`                    | Reserved and unused; leave blank                                |
| `DATABRICKS_HOST`, `DATABRICKS_TOKEN`                                                        | Optional configuration only; no connection attempt              |
| `MLFLOW_TRACKING_URI`                                                                        | Optional configuration only; no tracking attempt                |
| `ORCHESTRATOR_URL`                                                                           | Server-side frontend status target                              |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`                                          | Disposable local database defaults                              |
| `*_PORT`                                                                                     | Host-port mappings, listed in `.env.example`                    |

If changing local database credentials, update `DATABASE_URL` to match.
Postgres initialization variables apply only to a fresh volume.
Hosted Postgres can later replace the DSN (including the host's required TLS parameters)
without changing service business logic; migrations, repositories, and durable domain
writes are deferred. Disable the unused local database service when moving to a hosted setup.

`/health` is process liveness. `/system/status` returns HTTP 200 with `healthy` or
`degraded` plus per-component results. Disabled optional integrations do not degrade
the environment. A configured remote AI provider reports `not_implemented`.
Configured Databricks/MLflow settings report `configured_not_connected`, never a
false successful connection. The UI uses actual status responses and offers refresh.

## Testing and quality

```bash
uv sync --locked
npm ci
make check
make test
npm run build

# With the backend stack running:
make integration
```

Individual checks are `uv run ruff check .`, `uv run ruff format --check .`,
`uv run mypy`, `uv run pytest -m "not integration"`, `npm run lint`,
`npm run typecheck`, and `npm run format:check`.

To format: `uv run ruff format .` and `npm run format`.
Optional local hooks: `uv run pre-commit install`.
CI independently runs formatting, lint, strict types, tests, frontend production build,
frontend route smoke checks, and a full Compose integration job.

Frontend HTTP types are generated from the orchestrator's OpenAPI contract. After changing it:

```bash
uv run python scripts/export_openapi.py
npm run types:generate --workspace @lab/web
```

Commit the generated `apps/web/src/lib/schema.d.ts` change. CI detects drift.
See [tests/README.md](tests/README.md) for live integration overrides.

## Databricks and MLflow plan

The execution-event sink is currently disabled and performs no network or storage work.
The eventual path is raw execution events → Bronze → normalized traces in Silver →
evaluation/operational metrics in Gold → dashboards and version comparisons.
The evaluation package consumes recorded runs independently of orchestration.
Proposed tables: `cases`, `agent_runs`, `tool_calls`, `evaluation_results`, `model_usage`.

See [Databricks preparation](databricks/README.md) for ownership, schemas, and limitations.
There are no Delta pipelines, MLflow dependencies, remote adapters, or notebooks executing work yet.

## Guardrails and roadmap

All identifiers must use the `syn-` namespace; this is a naming guardrail, **not a PHI detector**.
Free text and logs must contain only synthetic fixtures. Services have no authentication in
this local milestone, bind published ports to loopback, and must not be exposed publicly.
See [security and privacy](docs/security-and-privacy.md).

Later milestones will add synthetic persistence/fixtures, versioned tool execution,
explicit human approval and pause/resume, provider adapters, tracing, standalone evaluation,
then Databricks/MLflow analytics. These are plans, not implemented capabilities.
See [roadmap](docs/roadmap.md). The PA agent requires an explicit future request.

## Reference documentation

Setup follows the official [Next.js installation](https://nextjs.org/docs/app/getting-started/installation),
[Tailwind Next.js guide](https://tailwindcss.com/docs/installation/framework-guides/nextjs),
and [Compose startup-order guidance](https://docs.docker.com/compose/how-tos/startup-order/).
