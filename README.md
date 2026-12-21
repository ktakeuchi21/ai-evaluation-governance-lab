# AI Evaluation & Governance Lab

[Try the pharma lab](https://kaitakeuchi.com/projects/pharma-lab/) · [Read the case study](https://kaitakeuchi.com/projects/ai-evaluation-governance-lab/) · [Run locally](docs/pharma-lab.md#run-locally)

A doctor’s office sends a signed page just before a case manager approves a follow-up.
Should the team still ask for the full note? Replay the case, change the program rule,
and inspect the evidence behind the decision.

![Patient support replay showing a signed page arriving before review and the resulting decision to withdraw a duplicate request](docs/images/pharma-replay.png)

## Pharma lab

- **Agent replay** runs 96 deterministic checks across patient support, medical affairs,
  commercial content and safety intake. Inspect the evidence, rule, proposal and review.
- **Benchmarks** compares 72 recorded Microsoft Foundry outputs with a rules template.
  Inspect retrieval, run a blinded review or import a second model’s results.
- **Release review** turns a failure into an assigned issue, retest and exportable pilot decision.
- **Business value** projects staff effort, patient and office follow-up, operating costs and payback.
- **Monitoring** simulates a regression, release hold and rollback across two versions.

The public demo includes a 56-second narrated tour. It uses fictional programs,
recorded evidence and local simulations. No sign-in or model call is required.
[Reproduce the tests and compare deployments](docs/pharma-lab.md).

## Local evaluation workbench

The app connects to Microsoft Foundry for model runs and keeps the evaluation evidence in a
local workbench. It includes prompt comparison, automatic checks, cost estimates, human
assessment forms, and an optional **Walkthrough** on every page.

[Case study](docs/case-study/README.md) · [One-page PDF](docs/case-study/ai-evaluation-case-study.pdf) ·
[Evaluation results](evaluation/README.md#recorded-foundry-comparison) · [Run locally](#open-the-evaluation-workbench)

![Evaluation workbench showing a held-out case, scenario selection, source evidence, and the grounded model output](docs/images/ai-evaluation-workbench.png)

## What you can do

| Page        | Use it to                                                                                    |
| ----------- | -------------------------------------------------------------------------------------------- |
| Pharma lab  | Replay a decision, compare candidates, review a release and simulate the rollout.            |
| Overview    | Check service health and open the workbench.                                                 |
| Cases       | Browse patient records and documents, check eligibility, and record a message.               |
| Evaluations | Search scenarios, inspect source quotes, compare prompts, and save an assessment.            |
| Runs        | Inspect saved runs or start a configured Foundry evaluation with explicit cost confirmation. |
| Governance  | Review saved judgments and reopen an output that needs attention.                            |

Walkthroughs highlight a few useful sections, explain how to use them, and support Back, Next,
Escape, keyboard navigation, and smaller screens. They are available in the case detail workspace too.

<details>
<summary>See the guided walkthrough</summary>

![Walkthrough highlighting the run summary with a short explanation and a Next button](docs/images/ai-evaluation-walkthrough.png)

</details>

This portfolio project uses synthetic cases. It runs locally and supports administrative review;
coverage decisions and real patient workflows are outside its scope.

## What the evaluations found

Two fixed prompts produced **72 outputs across 36 cases**: an original 24-case set and a separate
12-case holdout set. Each output was checked against eight explicit rules.

| All automatic checks passed | Baseline | Grounded checklist |
| --------------------------- | -------: | -----------------: |
| Original set                |  24 / 24 |            24 / 24 |
| Holdout set                 |  11 / 12 |            12 / 12 |

The useful failure was **case 31**. Baseline noticed an attachment for another patient but omitted
the identity-mismatch flag and chose the wrong next step. The grounded prompt caught the conflict,
although its summary still needed editing for length.

A separate Foundry groundedness evaluator scored two selected case-18 summaries **2/5 and 4/5**.
Its reasoning also revealed problems in how it interpreted embedded instructions. This prompted
a closer look at the judge itself, alongside the generated answers.

Automatic passes are rule-check results, not an accuracy score. The small sample and same-model
judge do not establish a reliable prompt winner. Expert review and a staff timing study are the
next steps. Recorded model usage across generation and judging totaled **about $0.33 in estimated
token cost**. See [the reports and analysis](evaluation/README.md) for counts, rates, and limitations.

## Architecture and stack

```mermaid
flowchart LR
  Web["Next.js Lab UI"] -->|HTTP via server-only proxy| API["FastAPI orchestrator"]
  API -->|cases| O[("orchestrator schema")]
  API -->|HTTP| EHR["EHR simulator"] --> E[("ehr schema")]
  API -->|HTTP| Docs["Document simulator"] --> D[("documents schema")]
  API -->|HTTP| Payer["Payer simulator"] --> P[("payer schema")]
  API -->|HTTP| Comms["Communications simulator"] --> C[("communications schema")]
  API -. future reasoning .-> Gateway["Provider-neutral gateway / local mock"]
  Web -->|local evaluation proxy| Eval["FastAPI evaluation service"]
  Dataset["Frozen cases + prompts"] --> Eval
  Eval -->|run snapshots + assessments| ReviewDB[("Evaluation SQLite")]
  Eval -->|explicit live job| Gateway
  Gateway -->|Azure CLI identity| Foundry["Microsoft Foundry model"]
  API -. future events .-> Analytics["Disabled Databricks / MLflow boundary"]
```

The five simulator/runtime schemas share one PostgreSQL instance. Runtime services access only their own
schema; the orchestrator gets simulator data through HTTP. Migration/fixture commands
are the explicit administrative exception. Evaluation owns a separate local SQLite store and cannot
write to case operations.

| Area              | Stack                                                                                      |
| ----------------- | ------------------------------------------------------------------------------------------ |
| Frontend          | Next.js 16, React 19, TypeScript, Tailwind CSS 4                                           |
| Backend           | Python 3.13, FastAPI, Pydantic 2, HTTPX                                                    |
| Database          | PostgreSQL 17, psycopg 3, versioned SQL migrations                                         |
| Development       | Docker Compose, uv and npm workspaces with lockfiles                                       |
| Quality           | pytest, Playwright, Ruff, strict mypy/TypeScript, ESLint, Prettier                         |
| Evaluation        | Microsoft Foundry adapter, versioned datasets and prompts, SQLite run and assessment store |
| Future boundaries | Managed tracing, Databricks/Delta, MLflow                                                  |

See [architecture](docs/architecture.md), [ADRs](docs/decisions/), and the
[complete repository tree](docs/repository-tree.md).

## Prerequisites

- Docker Desktop for Apple Silicon, installed and running.
- Node.js 24 and its bundled npm, matching `.nvmrc` and `package.json`.
  An existing compatible installation is sufficient; nvm is optional.
- uv 0.12.14 for host Python development and tests. `uv sync` can provision Python 3.13.
- Free ports 3000, 5432, and 8000–8005, or configured alternatives.

No model-provider key, Databricks account, or other external account is required for the local lab.

## Foundry case preparation pilot

### Open the evaluation workbench

Install the locked dependencies once, then start the evaluation API and frontend in separate terminals:

```bash
uv sync --locked
npm ci
make eval-start
```

```bash
npm run dev
```

Open [Evaluations](http://127.0.0.1:3000/evaluations) and select **Walkthrough** for a guided introduction.
Recorded review works without Docker or Azure sign-in. The bundled reports preserve the original
model outputs and checks; assessments are stored separately in ignored
`output/evaluation/evaluation.sqlite3`. To use Cases and the service dashboard, also follow
[Start and initialize](#start-and-initialize).

Search scenarios, compare prompt variants, inspect source quotes, and assess usefulness, claim
support, and conciseness. The optional timer records review duration; a staff study would be needed
to measure time saved. [Governance](http://127.0.0.1:3000/governance) collects saved assessments.

For live evaluations, stop the recorded service and start `make eval-start-live` after configuring
`.env.foundry`. The [Runs screen](http://127.0.0.1:3000/runs) then permits an explicit paid start
with a selected dataset, prompt, case limit, and output-token ceiling. Nothing runs on startup.
The named pricing profile assumes the verified GPT-5-mini deployment; update it if the Azure
deployment changes. Estimates are not Azure spending caps or invoices. Interrupted requests may
incur cost without a returned result. See [evaluation API boundaries](evaluation/API.md).

The separate 12-case `case-prep-holdout-v1` set extends the original 24 scenarios. Its expected
answers stay out of prompts. Both fixed prompt variants are evaluated without tuning on this set.

Use one Foundry project alongside this repository. Foundry supplies a deployed model; the lab
supplies synthetic inputs, versioned prompts, and independent checks. The first task is to prepare
a case for a human: summarize supported facts, cite documents, identify missing information, and
draft the next administrative step. It cannot approve coverage, alter cases, or send messages.

### Create your Azure project

1. Create an [Azure account](https://azure.microsoft.com/en-us/free/) with an active subscription.
   Complete sign-in and billing verification yourself. Trial eligibility and model quota depend
   on the account; do not assume the model is free.
2. Open [Foundry](https://ai.azure.com/) and reuse your existing project, or select **New Foundry**
   and create one such as `healthcare-case-prep` in a dedicated resource group.
3. Under **Build → Models → Deploy → Deploy a base model**, choose an available structured-output
   model. Microsoft's quickstart uses `gpt-5-mini`. Name its deployment `case-prep-mini`.
   Choose a Standard deployment appropriate to your subscription and region.
4. Copy the **project endpoint** from the project overview. It has this shape:
   `https://RESOURCE.services.ai.azure.com/api/projects/PROJECT`.

These steps follow Microsoft's [resource setup guide](https://learn.microsoft.com/en-us/azure/foundry/tutorials/quickstart-create-foundry-resources).
Check the displayed model pricing and quota before deploying. A resource-group budget alert can
help track usage; it does not cap spending. This experiment needs one model and no search index
or hosted agent compute. See [Foundry cost management](https://learn.microsoft.com/en-us/azure/foundry/concepts/manage-costs).

### Connect the local pilot

The adapter uses your Azure CLI identity with the Foundry project endpoint and Responses API.
No OpenAI Platform account or API key is needed. Azure access must include permission to invoke
the project's model; Microsoft's setup guide explains the required roles.

```bash
# Install Azure CLI on macOS if it is not already installed.
brew install azure-cli
az login
uv sync --locked
if [ ! -f .env.foundry ]; then cp .env.foundry.example .env.foundry; fi
```

Set `AZURE_FOUNDRY_PROJECT_ENDPOINT` in `.env.foundry` to your project endpoint and `AI_MODEL`
to the exact deployment name. Keep the existing `.env` on `AI_PROVIDER=mock`. The separate
configuration is ignored by Git and is only loaded by the Foundry commands below.

```bash
make foundry-check    # Validate the dataset and local configuration; no Azure request.
make foundry-preview  # Inspect one synthetic prompt; no Azure request.
make foundry-run      # Send ONE synthetic case to Azure; model usage can incur charges.
```

`foundry-check` reports local readiness only. Successful inference is the connection test.
The [SDK quickstart](https://learn.microsoft.com/en-us/azure/foundry/quickstarts/get-started-code)
explains project authentication. The adapter uses bounded requests, no inference retries, and
`store=False`; Azure service logging and retention are governed separately by Azure settings.

You can paste the preview prompt into Foundry's model playground to experiment directly in the
portal. The command-line runner additionally supplies a strict output schema and applies the
same checks across cases. This is a model-backed assistant experiment; it does not create a
managed Foundry agent or enable tracing. A separate native-evaluation runner assesses recorded
summaries using Foundry's built-in groundedness evaluator; see the recorded evidence below.

### Compare prompt variants

After a successful single request, run the authored 24-case dataset against each prompt:

```bash
make foundry-run FOUNDRY_FLAGS='--limit 24 --variant baseline'
make foundry-run FOUNDRY_FLAGS='--limit 24 --variant grounded'
```

Each run writes a new report beneath `output/foundry/`, ignored by Git. Reports identify the
dataset and prompt versions, record per-case outputs and failures, latency and available token
usage, and score explicit structured criteria. They do not invent a monetary cost or staff time
savings. A failed request remains in the evaluation denominator.

The dataset's referral-and-summary requirement is an invented administrative exercise, not a
clinical or payer rule. It includes missing and conflicting information, unavailable sources,
and embedded instructions that the model should treat as document content. Ground-truth expected
answers are kept out of model prompts. Quotation and citation checks verify evidence references;
a human still needs to assess whether free-text claims are supported and useful. This small set
is interview/demo evidence, not production validation.

Both prompt variants receive the same source snapshots. The `grounded` variant adds an explicit
checking checklist; it does not add retrieval or use Foundry's built-in groundedness evaluator.
Inputs already identify document kinds, patient IDs, and eligibility. This experiment tests
structured rule-following, not extraction from raw documents or real service integration.

The [case study](docs/case-study/README.md) explains the product decisions, the case-31 failure,
and a proposed staff pilot. The [recorded comparison](evaluation/README.md#recorded-foundry-comparison)
contains measured results, the holdout analysis, and the native evaluator demonstration.

## Start and initialize

Run from the repository root:

```bash
cd "/Users/kaitakeuchi/Documents/ChatGPT/AI Eval"
# Create local configuration only if it does not exist.
if [ ! -f .env ]; then cp .env.example .env; fi

docker compose up --build --wait --wait-timeout 180
make migrate
make seed
make data-status
npm ci
npm run dev
```

Open [the dashboard](http://127.0.0.1:3000) or [Cases](http://127.0.0.1:3000/cases).
Keep the frontend terminal running. After initialization, ordinary startup is
`docker compose up -d --wait` followed by `npm run dev`. Rebuild containers after backend edits.

| Service        | Host address                         |
| -------------- | ------------------------------------ |
| Frontend       | http://127.0.0.1:3000                |
| Orchestrator   | http://127.0.0.1:8000                |
| Payer          | http://127.0.0.1:8001                |
| EHR            | http://127.0.0.1:8002                |
| Documents      | http://127.0.0.1:8003                |
| Communications | http://127.0.0.1:8004                |
| Evaluations    | http://127.0.0.1:8005 (host process) |
| PostgreSQL     | 127.0.0.1:5432, database `lab`       |

Each API exposes `/health`, `/docs`, and `/openapi.json`. `/health` proves process liveness;
`/system/status` checks simulator reachability and database connectivity. It does not prove
migrations have been applied. Domain requests return a useful 503 if tables are missing.
Optional integrations are reported as disabled or unimplemented, never falsely connected.

If the browser cannot connect, inspect `docker compose ps`, `docker compose logs`, and the
frontend terminal. Verify `curl http://127.0.0.1:8000/system/status`. Avoid starting a duplicate
frontend when port 3000 already belongs to this project.

## Synthetic fixtures and data commands

Versioned definitions live in [fixtures/synthetic-v1.json](fixtures/synthetic-v1.json).
All six cases begin in `draft` at a fixed UTC timestamp. Patient IDs end in `001`–`006`;
case UUIDs end in the corresponding digit.

| Patient                          | Documents                 | Eligibility                       |
| -------------------------------- | ------------------------- | --------------------------------- |
| Demo Alpha / `syn-patient-001`   | Referral and summary      | eligible                          |
| Demo Bravo / `syn-patient-002`   | Empty, registered patient | eligible                          |
| Demo Charlie / `syn-patient-003` | One document              | ineligible                        |
| Demo Delta / `syn-patient-004`   | One document              | authored unknown                  |
| Demo Echo / `syn-patient-005`    | Empty, registered patient | unknown because no fixture exists |
| Demo Foxtrot / `syn-patient-006` | Two documents             | eligible                          |

The baseline contains six patients, six document registrations, six documents, five
eligibility fixtures, six cases, and zero messages. All fixture records carry `synthetic=true`
and `fixture_version=synthetic-v1`.

```bash
make migrate      # Apply unapplied SQL files, in filename order within each schema.
make seed         # Insert missing baseline rows; identical rows are left alone.
make data-status  # Counts and number of developer-created/modified records; no message bodies.
```

Migrations and seed run transactionally with an administrative lock. Applied migrations have
stored checksums; changing an applied file is rejected. Add a new migration instead.
Seed preserves unrelated rows and aborts the entire seed if an existing fixture ID has different
values. It never silently overwrites an edited fixture. Run migration before seed; tables are
not created by ordinary HTTP requests. See [ADR 0005](docs/decisions/0005-service-owned-persistence.md).

### Reset to the baseline

**Reset removes sandbox-created records and restores edited or missing fixtures.** Inspect first:

```bash
make data-status
make reset RESET_FLAGS=--confirm-reset
```

If created or modified records exist, reset refuses. Only after intentionally choosing to
delete those records, use:

```bash
make reset RESET_FLAGS='--confirm-reset --allow-user-records'
```

Without flags, `make reset` fails. Reset checks the local host, database name, and project marker,
locks the owned tables before inspecting records, and truncates/reseeds them in one transaction.
It refuses arbitrary remote targets, unmarked databases, and names other than `lab` or generated
`lab_test_<hex>` names. It never uses `CASCADE`, removes unrelated schemas, or deletes volumes.
Custom database names can support runtime/migrations but are intentionally ineligible for reset.
See [ADR 0006](docs/decisions/0006-fixtures-reset-and-message-idempotency.md).

### Preserve data when stopping

Stop the frontend with Ctrl+C and use `docker compose down` for the backend. The named
PostgreSQL volume remains. API restarts and container rebuilds also preserve stored data.
`docker compose down --volumes` deletes the database volume; it is not the guarded reset command.

## Walk through a case

1. Open [Cases](http://127.0.0.1:3000/cases), then **Demo Alpha**.
2. Inspect the patient record, case status, referral, and summary. **Walkthrough** explains each section.
3. Select **Check eligibility**. The `eligible` result appears; expand **Result details** for its explanation.
4. Enter a message under **Message body**, keeping recipient `syn-provider-001`.
5. Select **Record message**. **Message recorded** appears with a receipt and saved time.
6. Save the receipt ID to retrieve it later. A page reload does not reload the last receipt;
   the API retains it. Use the retrieval route below.
7. Inspect Bravo for an empty-document example and Charlie for an ineligible fixture.

The UI prevents pending duplicate submissions. Retrying an unchanged message in the same mounted
page reuses its request UUID. Reloading the page starts a new request; API callers should retain
their request UUID across uncertain outcomes. Editing after success permits a new message.

## API contracts

The orchestrator's interactive contract is at [API docs](http://127.0.0.1:8000/docs).

| Operation   | Orchestrator route                           | Behavior                                                                    |
| ----------- | -------------------------------------------- | --------------------------------------------------------------------------- |
| List        | `GET /cases?limit=20&offset=0`               | Bounded 1–50, offset 0–100000, patient summaries                            |
| Create      | `POST /cases`                                | `{ "patient_id": "syn-patient-001" }`; checks EHR through HTTP, returns 201 |
| Retrieve    | `GET /cases/{case_id}`                       | Stored case or 404                                                          |
| Context     | `GET /cases/{case_id}/context`               | Patient and documents through HTTP; partial failure states                  |
| Eligibility | `POST /cases/{case_id}/eligibility`          | Fixture result; no request body or case mutation                            |
| Record      | `POST /cases/{case_id}/messages`             | Required request UUID, synthetic recipient, body; returns 202               |
| Receipt     | `GET /cases/{case_id}/messages/{message_id}` | Stored message, checked against the requested case                          |

Direct simulator contracts remain `GET /patients/{patient_id}` on EHR,
`GET /patients/{patient_id}/documents` on Documents, `POST /eligibility/check` on Payer,
and `POST /messages` plus `GET /messages/{message_id}` on Communications.

EHR returns 404 for unknown patients. Documents returns 404 for an unregistered patient and
an empty list for a registered patient without documents. Payer returns `unknown` with a null
fixture version when no authored fixture exists. This response never implies a clinical decision.

Example recording request (use a fresh UUID for a different message, and reuse it for a retry):

```bash
curl --fail-with-body -X POST \
  http://127.0.0.1:8000/cases/10000000-0000-4000-8000-000000000001/messages \
  -H 'Content-Type: application/json' \
  -d '{"request_id":"20000000-0000-4000-8000-000000000001","recipient_id":"syn-provider-001","body":"Invented walkthrough message."}'
```

Replace `RECEIPT_ID` with the returned `message_id`:

```bash
curl --fail-with-body \
  http://127.0.0.1:8000/cases/10000000-0000-4000-8000-000000000001/messages/RECEIPT_ID
```

Message bodies accept 1–2000 characters, recipients use the bounded `syn-` convention, and the
only accepted channel is `synthetic`. Duplicate request UUIDs return the existing receipt if
content matches; different content returns 409. `delivered` is always false, including a database
constraint. GET requests cannot create messages. Nothing logs or sends message bodies externally.

Validation errors return 422, missing records 404, unavailable dependencies 503, timeouts 504,
and invalid simulator responses 502. Context responses distinguish `available`, `not_found`, and
`unavailable`; failed documents use null, never a fabricated empty list. Outbound calls are bounded
and are not automatically retried. Case timestamps are timezone-aware.

## Configuration and native development

Keep `.env` ignored and preserve its existing values. Compose uses Docker DNS names; the frontend
loads root configuration server-side. No credentials use `NEXT_PUBLIC_` variables.

| Variables                                                                                    | Purpose                                                                                 |
| -------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| `DATABASE_URL`                                                                               | Standard Postgres DSN for each service's repository                                     |
| `PAYER_SERVICE_URL`, `EHR_SERVICE_URL`, `DOCUMENT_SERVICE_URL`, `COMMUNICATIONS_SERVICE_URL` | Orchestrator HTTP targets                                                               |
| `ORCHESTRATOR_URL`                                                                           | Server-only frontend target                                                             |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `*_PORT`                                | Local Compose settings                                                                  |
| `AI_PROVIDER`, `AI_MODEL`                                                                    | Default mock / mock-v1; optional azure_foundry in the separate evaluation configuration |
| Provider keys                                                                                | Reserved and unused; leave blank                                                        |
| `DATABRICKS_HOST`, `DATABRICKS_TOKEN`, `MLFLOW_TRACKING_URI`                                 | Optional boundary only; no export or connection                                         |

Postgres initialization variables apply to a fresh volume. Changing a password in `.env` does
not change a password already stored in Postgres. Hosted Postgres can later replace the DSN with
appropriate TLS parameters; destructive reset remains local-only.

For optional host-native Python development, with local PostgreSQL available:

```bash
uv sync --locked
export DATABASE_URL='postgresql://lab:lab_local_only@127.0.0.1:5432/lab'
uv run --locked python -m scripts.manage_data migrate
uv run --locked python -m scripts.manage_data seed
uv run --locked python scripts/dev_services.py
```

Do not run native APIs on ports occupied by Compose. Native defaults use loopback simulator URLs;
do not export the root Docker service URLs unchanged. Admin commands accept `LAB_DATABASE_URL`
as an explicit override before `DATABASE_URL`, then use the default local lab DSN. They do not
implicitly load `.env`; `make migrate/seed/reset` use the environment inside the orchestrator.

Parallel checkouts need distinct Compose project names, published ports, and frontend ports.
Use `docker compose -p lab-feature ...`, configure matching `.env` ports and `ORCHESTRATOR_URL`,
and run `npm run dev -- --port 3001`. For make's Compose commands, set `COMPOSE_PROJECT_NAME`
consistently. Never share a development database between isolated test runs.

## Tests and quality

```bash
uv sync --locked
npm ci
make check
make test
# PostgreSQL must be available; tests create and remove their own databases.
make integration
npx playwright install chromium
make browser-test
# Standalone production build (stop a dev server using the same output directory first).
npm run build
```

`make browser-test` builds into `.next-verification`, starts the case APIs, an isolated evaluation
service, and a production frontend on temporary ports, and runs 15 Chromium regression tests.
It preserves the regular `.next` development output. Screenshots and failure traces go to
`output/playwright/` and are ignored by Git.

Integration tests connect through `TEST_DATABASE_ADMIN_URL` (default: local `lab` on port 5432)
only to create a uniquely named `lab_test_<uuid>` database. All domain writes and destructive tests
use that generated database; cleanup drops only that name. The role needs CREATE DATABASE permission.
Changing `DATABASE_URL` does not redirect tests into the developer database. Native test commands
do not automatically load `.env`; export a host-compatible test admin DSN for nondefault ports.

CI runs unit and quality checks, contract drift detection, production builds, Compose image builds,
repeated migration/seed initialization in its disposable environment, packaged API context checks,
isolated backend integration tests, and browser tests. CI volume removal is restricted to its own
runner. See [tests](tests/README.md) and [validation evidence](docs/validation.md).

After changing API contracts:

```bash
uv run --locked python scripts/export_openapi.py
npm run types:generate --workspace @lab/web
```

Commit the generated `apps/web/src/lib/schema.d.ts`. Format with `uv run ruff format .` and
`npm run format`; optional hooks use `uv run pre-commit install`.

## Roadmap and limits

The gateway, execution-event boundary, evaluation directories, and proposed analytical schemas
remain available for future work. The analytics plan is raw events → Bronze → normalized traces
in Silver → independent evaluations and Gold metrics → comparisons/dashboards. It is not active.

The evaluation workbench provides recorded comparisons, bounded live jobs, and saved assessments.
Controlled agents, tool-call records, and approval/pause/resume for actual workflow actions remain
future work. Managed tracing, MLflow, and Databricks are deferred. See [roadmap](docs/roadmap.md).

The current schemas share a development database role; ownership is enforced by the runtime code,
not separate database grants. There is no authentication, PHI detection, or compliance certification.
Keep the application local. See [security and privacy](docs/security-and-privacy.md).
