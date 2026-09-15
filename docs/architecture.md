# Architecture

## Milestone 2 scope

The application supports persisted synthetic cases and manual simulator actions. It executes no
agent, clinical reasoning, model inference, or evaluation. Solid arrows are implemented runtime
interactions; dotted arrows are future capabilities.

```mermaid
flowchart TB
  Browser["Browser: Cases and status"] --> Web["Next.js server-only HTTP boundary"]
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

The gateway remains an interface and deterministic local mock; case operations do not call it.
Remote adapters are unimplemented. The analytics sink is disabled and stores/exports nothing.
Supplying optional credentials does not imply a successful connection or enable cloud integrations.
Evaluation imports remain separate from execution. Future deterministic code will own state
transitions and permissions; model proposals will not constitute authorization.

## Local runtime and tests

Compose runs PostgreSQL and five non-root API containers with native ARM64 images. Next.js runs
separately through npm and uses Webpack. No broker, agent framework, cloud deployment, authentication,
or extra storage engine is introduced.

Integration tests create a unique disposable database and five real subprocess APIs on temporary
ports. Browser tests add a separate production frontend built into `.next-verification`. Tests never
reset the active lab database. Process and database cleanup target only resources created by the
runner. Docker builds and Compose checks independently verify packaged distributions and service DNS.
