# Roadmap

## Milestone 1 — foundation

Service/package boundaries, shared schemas, Docker Compose, database connectivity, a mock-only
AI interface, status UI, tests/CI, and disabled optional analytics configuration.

## Milestone 2 — synthetic state and manual tools

Service-owned schemas, explicit migrations, reproducible fixtures, guarded reset, stateful
simulators, bounded HTTP clients, case APIs, and a connected Cases interface. Manual eligibility
retrieval and idempotent synthetic-message recording preserve case status. No agent runs.
See [validation](validation.md) for execution evidence and [architecture](architecture.md).

## Milestone 3 — controlled execution (requires a new explicit request)

Versioned runs and tools, deterministic state transitions, recorded tool calls, and durable human
review requests with explicit approval/pause/resume. Introduce a provider adapter only when requested.
An action proposed by a model must not itself authorize execution.

## Milestone 4 — tracing and independent evaluation

Capture execution events and observed latency/usage/cost. Evaluate task completion, tool correctness,
escalation, policy compliance, unsafe actions, hallucinations, reliability, and regression separately
from execution. Version datasets, evaluator definitions, agents, models, and pricing inputs.

## Milestone 5 — analytics and comparison

Optional MLflow tracing/tracking and Databricks export, Bronze/Silver/Gold datasets, experiments,
and comparison dashboards. Local development continues without cloud accounts.

Deferred from Milestone 2: PA agent/autonomous loop, clinical rules, real healthcare APIs, actual
message delivery, live model requests, evaluation scoring, pipelines, auth, and deployment.
