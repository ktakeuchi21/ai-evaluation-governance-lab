# Architecture

## Pharma evaluation and release review

The Next.js route at `/pharma` and the public demo share React components and scoring code.
The standalone build bundles only the sanitized case and benchmark snapshot, the interface
and the narrated tour. It has no path to the server-side job runner. A separate CLI can
produce local reports for import.

```mermaid
flowchart LR
  Fixtures[Versioned records and rules] --> Replay[Deterministic replay]
  Receipt[Foundry receipts] --> Scores[Independent scoring]
  Runner[Bounded local runner] --> Import[Validated JSON import]
  Import --> Scores
  Scores --> Review[Blind ratings and calibration]
  Review --> Release[Scoped decision history]
  Replay --> Release
  Monitoring[Simulated deployment windows] --> Release
  Release --> Export[Evidence export]
  Inputs[Operating assumptions] --> Value[Capacity and burden forecast]
```

See [the evaluation protocol](pharma-lab.md) for the precise checks, persistence and boundaries.

## Milestone 2 scope

The application supports persisted synthetic cases and manual simulator actions. A separate local
evaluation service runs bounded Foundry requests and stores reviews of authored synthetic inputs.
Case operations execute no agent or clinical reasoning. Solid arrows are implemented runtime
interactions; dotted arrows are future capabilities.

```mermaid
flowchart TB
  Browser["Browser: Cases, evaluations and reviews"] --> Web["Next.js server-only HTTP boundary"]
  Web --> API["FastAPI orchestrator"]
  API -->|HTTP| EHR["EHR simulator"]
  API -->|HTTP| Docs["Document simulator"]
  API -->|HTTP| Payer["Payer simulator"]
  API -->|HTTP| Comms["Communications simulator"]
  subgraph PostgreSQL["One local PostgreSQL instance"]
    O[("orchestrator.cases")]
    E[("ehr.patients")]
    D[("documents: registrations and documents")]
    P[("payer.eligibility_fixtures")]
    C[("communications.messages")]
  end
  API --> O
  EHR --> E
  Docs --> D
  Payer --> P
  Comms --> C
  API -. future reasoning .-> Gateway["Provider-neutral AI gateway / deterministic mock"]
  Web --> EvalAPI["Local FastAPI evaluation service"]
  Frozen["Authored dataset and fixed prompts"] --> EvalAPI
  EvalAPI --> EvalDB[("Evaluation SQLite: snapshots, jobs, reviews")]
  EvalAPI -->|explicit live job| Gateway
  Gateway --> Foundry["Microsoft Foundry deployment"]
  Human["Human reviewer"] -. future durable approval and resume .-> API
  API -. future events .-> Sink["Disabled event sink"]
  Sink -. future export .-> Bronze[("Databricks Bronze")]
  Bronze -. normalize .-> Silver[("Silver traces")]
  Silver -. independent evaluation .-> Evaluation["evaluation/"]
  Evaluation -. results .-> Gold[("Gold metrics")]
  Sink -. future tracing .-> MLflow["MLflow"]
```

## Data ownership

Each simulator is a separate distribution, process, and Docker container. Its repository uses
only its own schema. The orchestrator reads/writes cases and calls simulators through HTTP.
There are no cross-service SQL joins or foreign keys, and no direct frontend database access.
Documents owns its patient-registration table, allowing it to distinguish an unregistered patient
from a registered patient with no documents without reading EHR tables.

`packages/shared-models` contains Pydantic HTTP/value contracts, not ORM entities. SQL row storage
and migration definitions live with their owning service. `packages/lab-storage` provides only
connection lifetime, transaction handling, and safe database errors. There is no general ORM.
Runtime connections accept standard `DATABASE_URL` DSNs and close after each operation. Connection,
statement, and total-operation deadlines bound failures. A future pool can be added when needed.

One development role has access to the whole local database. Schema ownership is a code boundary,
not privilege isolation. Separate grants/roles are deferred. See [ADR 0005](decisions/0005-service-owned-persistence.md).

## Explicit administration

`python -m scripts.manage_data` applies versioned SQL migrations, seeds fixtures, reports counts,
and performs guarded reset. Only this developer administration layer touches multiple schemas.
No fixture-management or destructive reset endpoint is exposed.

Each schema tracks applied migration filenames, checksums, and timestamps. Migration application
is explicit, ordered, transactionally committed, and rejects changed applied files. The
`lab_control.environment` marker identifies the project, database name, and local synthetic purpose.
Seed is repeatable, compares existing IDs, and rolls back on conflicts rather than overwriting.

Reset validates its target before connecting, requires explicit flags, checks the marker,
locks owned tables before detecting developer records, and truncates/reseeds in one transaction.
It never uses CASCADE. Administrative commands use an advisory lock to coordinate with each other.
Fixture version `synthetic-v1` describes fixed invented records. See [fixtures](../fixtures/README.md)
and [ADR 0006](decisions/0006-fixtures-reset-and-message-idempotency.md).

## HTTP operations and failures

The orchestrator offers case list/create/get/context plus manual eligibility and message actions.
Creating a case first confirms its patient through EHR HTTP. Cases use UUIDs, aware timestamps,
and the existing status enum. Eligibility and message actions do not change case status.

Simulator calls validate both response structure and returned identities. Calls have finite
HTTP/operation timeouts and bounded concurrency. There is no write retry or autonomous loop.
Missing records return 404, validation errors 422, conflicting request IDs 409, unavailable
simulators 503, timeouts 504, and malformed simulator responses 502.

Context reads preserve partial results: patient and documents have explicit available/not-found/
unavailable statuses. An empty document list is valid only for a registered patient; unavailable
results contain null. Eligibility is an authored eligible/ineligible/unknown value. No fixture
means unknown with a null fixture version. It never implies PA approval.

Messages are stored with unique request UUIDs. Replaying identical content returns the same
receipt; conflicting content returns 409. PostgreSQL arbitrates concurrent duplicate requests.
A timeout can happen after a successful commit, so callers retain and reuse the request UUID.
`delivered=false`, `synthetic=true`, and the synthetic channel are enforced in storage and models.
There is no delivery SDK or message-body logging.

## Frontend

The shell/navigation remain. Cases list and detail components fetch typed API data, show loading,
empty and failure states, and expose explicit actions with pending feedback. Labels, focus rings,
keyboard access, and responsive layouts remain visible. No agent metrics are invented.

Next.js forwards a narrow set of case operations to the server-only `ORCHESTRATOR_URL`; it rejects
unrelated paths, cross-origin writes, and oversized bodies. Host headers preserve the actual browser
origin because NextURL normalizes loopback IPs to localhost. Response caching is disabled.
Generated OpenAPI TypeScript contracts and CI drift checks keep Python and frontend shapes aligned.

The message form disables pending/successful submissions and retains the request UUID for an
unchanged retry within the mounted page. A page reload clears that client state, not the stored
message. Receipt retrieval is available by API; a message history UI is deferred.

## Health, AI, and analytics boundaries

`/health` is liveness. Orchestrator `/system/status` concurrently checks all simulators and
Postgres connectivity, returning actual component states and aggregate healthy/degraded at HTTP 200.
It is not a migration-readiness check. Failed domain queries safely explain missing initialization.

The gateway offers a deterministic local mock and an optional Foundry project adapter; case
operations do not call it. The Foundry adapter is invoked by the case-preparation CLI or explicitly
enabled evaluation jobs. Other remote adapters are unimplemented. The analytics sink is disabled and stores/exports nothing.
Supplying optional credentials does not imply a successful connection or enable cloud integrations.
Evaluation imports remain separate from execution. Future deterministic code will own state
transitions and permissions; model proposals will not constitute authorization.

### Foundry pilot boundary

`scripts/foundry_demo.py` reads an authored synthetic evaluation dataset, builds a versioned prompt
without the expected answer, invokes `AIProvider.generate_structured` only with `--live`, and passes
the result to independent checks in `evaluation/case_prep.py`. This pilot does not read or mutate
the running lab database. Its examples extend the lab's synthetic administrative use case with
specific documentation and failure scenarios; they are not live Cases API snapshots.

The Foundry adapter authenticates through `AzureCliCredential` against an explicitly configured
HTTPS project endpoint. Async SDK clients are scoped to each bounded request, inference retries
are disabled, and responses are requested with `store=False`. This does not override Azure service
logging or retention policies. Secrets and raw SDK errors are excluded from local reports.

Reports beneath ignored `output/foundry/` retain synthetic outputs and minimal request metadata,
dataset/prompt versions and hashes, per-case failures, latency, available usage, and structured
evaluation checks. They leave monetary cost and unmeasured human outcomes unreported. Successful
citation/quotation checks do not establish that every free-text claim is supported. Foundry-hosted
tracing, managed agents, and durable approval of workflow actions are separate future integrations.
The separate `foundry_native_eval.py` runner can assess two recorded summaries through Foundry's
hosted groundedness evaluator. It stores remote IDs and read-only result receipts locally; it
does not add a native-evaluator launch button to the web app.

### Evaluation workbench

The Next.js evaluation proxy forwards only allowlisted paths to the loopback FastAPI service on
port 8005. It verifies local Host and same-origin writes; the backend independently verifies the
peer, Host, Origin, trusted header, content type, and body size. No provider credentials reach
the browser. Configuration readiness does not establish a successful Azure connection.

The service owns a small SQLite database under ignored `output/evaluation/`. This is a deliberate
local evaluation exception to PostgreSQL runtime storage. It has no simulator database access.
Immutable run snapshots include source inputs, expectations, prompts, outputs, and checks.
Reviewer assessments have their own revision and timestamp; they do not alter automatic scores.
They are latest saved assessments, not an append-only audit trail.

Jobs have UUID idempotency, one active worker, bounded case/output counts, and no inference retries.
Each started case and completed response is persisted. Cancellation stops remaining local work;
an in-flight request may still cost money. Restart marks orphaned jobs interrupted without replay.
Recorded mode makes no model calls. See [the API contract](../evaluation/API.md).

## Local runtime and tests

Compose runs PostgreSQL and five non-root API containers with native ARM64 images. Next.js runs
separately through npm and uses Webpack. No broker, agent framework, cloud deployment, authentication,
is introduced. The host-only evaluation process additionally owns local SQLite storage.

Integration tests create a unique disposable database and five real subprocess APIs on temporary
ports. Browser tests add a separate production frontend built into `.next-verification`. Tests never
reset the active lab database. Process and database cleanup target only resources created by the
runner. Docker builds and Compose checks independently verify packaged distributions and service DNS.
