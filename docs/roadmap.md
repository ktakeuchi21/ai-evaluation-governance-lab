# Roadmap

## Milestone 1 — foundation (this repository)

Service and package boundaries, shared schemas, Docker Compose, Postgres connectivity,
mock-only AI interface, status UI, tests/CI, and optional analytics configuration.
See [validation](validation.md) for completed checks and environment limitations.

## Milestone 2 — synthetic state and tools

Define reproducible synthetic case fixtures, migrations and repositories, stateful mock
service contracts, and a tool registry with real HTTP calls. Keep clinical semantics small
and explicit. No agent implementation begins without a separate user request.

## Milestone 3 — controlled execution

Versioned agent runs, deterministic state transitions, model adapter(s), recorded tool calls,
and durable human review requests. Add pause/resume and approval gates before governed actions.

## Milestone 4 — tracing and evaluation

Capture execution events and actual latency/usage/cost fields. Independently evaluate task
completion, tool correctness, escalation, policy compliance, unsafe actions, hallucinations,
reliability, and regression. Version datasets, evaluator definitions, agents, models, and prices.

## Milestone 5 — analytics and comparison

Add optional MLflow tracking/tracing and Databricks export; build Bronze/Silver/Gold datasets,
comparative experiments, and dashboards. Local development must continue without cloud accounts.

Deferred throughout milestone 1: full PA agent, medical decision rules, live healthcare APIs,
real outbound communication, paid model requests, evaluations, pipelines, and deployment.
