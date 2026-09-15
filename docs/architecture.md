# Architecture

## Scope and ownership

Milestone 1 establishes independently runnable boundaries, basic contracts, liveness,
dependency checks, a local mock provider, and a shell UI. No agent executes cases.
Solid lines below describe implemented interactions; dotted lines describe future work.

```mermaid
flowchart TB
  Web["Web UI — Next.js"] -->|GET /system/status| Orchestrator["Orchestrator — FastAPI"]
  Orchestrator -->|SELECT 1| Postgres[("Operational PostgreSQL")]
  Orchestrator --> Gateway["AI Gateway interface + mock"]
  Orchestrator -->|GET /health| Payer["Payer simulator"]
  Orchestrator -->|GET /health| EHR["EHR simulator"]
  Orchestrator -->|GET /health| Docs["Document simulator"]
  Orchestrator -->|GET /health| Comms["Communications simulator"]
  Comms --> Logs["Local synthetic message logs"]
  Orchestrator -. future tools .-> Payer
  Orchestrator -. future tools .-> EHR
  Orchestrator -. future tools .-> Docs
  Orchestrator -. future tools .-> Comms
  Human["Human reviewer"] -. future approval / resume .-> Orchestrator
  Orchestrator -. future raw execution events .-> Sink["ExecutionEventSink boundary"]
  Sink -. future export .-> Bronze[("Databricks Bronze")]
  Bronze -. normalize .-> Silver[("Silver traces")]
  Silver -. evaluate independently .-> Evaluation["evaluation/"]
  Evaluation -. results .-> Gold[("Gold metrics")]
  Sink -. future traces .-> MLflow["MLflow"]
  Gold -. future dashboards .-> Web
```

The gateway is a model interface, not a tool execution router. Future orchestrator
tools call simulators over HTTP. The gateway never reaches directly into service fixtures.

## Runtime boundaries

- **Web:** navigation and status only. Server-side HTTP fetch with a five-second deadline,
  no-store caching, and explicit offline UI. A refresh control gets a new status snapshot.
- **Orchestrator:** app factory, dependency liveness checks, PostgreSQL connection boundary,
  AI settings/factory, optional integration settings. Checks run concurrently and have deadlines.
- **Simulators:** separate FastAPI distributions and processes/containers. Every service owns
  its domain endpoint and generated OpenAPI documentation.
- **Shared models:** small Pydantic value contracts, not persistence entities. Python workspace
  imports keep schemas consistent. Frontend status types are generated from OpenAPI.
- **AI gateway:** abstract asynchronous text and structured generation. The deterministic mock
  validates caller-supplied fixture data against a Pydantic schema. Remote provider selection
  fails explicitly through the factory; status reports the unsupported adapter.
- **Evaluation:** a separate directory with no dependency from orchestration to evaluator code.
- **Analytics boundary:** a protocol and a disabled sink. Merely supplying credentials does
  not enable exports or imply verified connectivity.

## Data and persistence

Postgres is reserved for operational state. The current database adapter only connects
and executes `SELECT 1`; no domain tables are created and no shared objects are persisted.
A standard DSN allows a future hosted database and required TLS settings without redesign.

The EHR responds with a fixed synthetic identity for valid `syn-` IDs. Eligibility stays
`unknown`. Document metadata is a placeholder. Communications logs the requested JSON
message and returns a receipt; delivery is always false. Logs are not a durable message store.

Shared schemas cover patients, cases, runs, tool calls, and evaluation results.
UUIDs identify records; timestamps for domain execution use timezone-aware datetimes.
Unknown tool success/evaluation pass values remain null rather than implying success.

## Deterministic logic, reasoning, and human review

Future deterministic code will own state transitions, permissions, input validation,
tool dispatch, deadlines, and approval gates. LLM reasoning will sit behind the gateway
and propose actions or structured outputs. A proposal is not authorization to execute.

Cases and runs reserve `awaiting_human`. A later milestone must add durable review requests,
reviewer decisions, an audit trail, and explicit resume semantics. Execution must pause
before a gated side effect. No such workflow or enforcement is claimed in this foundation.

## Readiness and failure semantics

`/health` reports process liveness without external dependencies.
`/system/status` returns per-component health and aggregate `healthy`/`degraded` at HTTP 200.
Database and simulator failures degrade status; the API remains available to explain them.
Malformed health responses and mismatched service identities count as unavailable.
Exception details/credentials are not returned. Optional disabled integrations are neutral.

Compose starts the orchestrator after Postgres and simulators pass health checks.
This startup ordering does not provide runtime recovery; the status endpoint detects later failures.

## Local runtime and extension policy

One uv workspace and lockfile manage Python dependencies. Docker installs only the selected
service and its workspace dependencies into a non-root runtime using a shared Dockerfile.
The separate npm workspace keeps frontend development simple. Containers use image-native
architecture; no amd64 emulation is forced on Apple Silicon.

No broker, service mesh, agent framework, ORM, migration system, authentication stack,
or cloud deployment is introduced yet. Add these only when a concrete milestone needs them.
