# Roadmap

## Milestone 1 — foundation

Service/package boundaries, shared schemas, Docker Compose, database connectivity, a mock-only
AI interface, status UI, tests/CI, and disabled optional analytics configuration.

## Milestone 2 — synthetic state and manual tools

Service-owned schemas, explicit migrations, reproducible fixtures, guarded reset, stateful
simulators, bounded HTTP clients, case APIs, and a connected Cases interface. Manual eligibility
retrieval and idempotent synthetic-message recording preserve case status. No agent runs.
See [validation](validation.md) for execution evidence and [architecture](architecture.md).

## Foundry case preparation pilot

An optional, explicitly invoked CLI uses a Microsoft Foundry project model to prepare a synthetic
case for human review. The Azure adapter uses Azure CLI identity, bounded Responses requests,
and validated structured output. A separate 24-case authored dataset and two prompt variants
support independent checks and local reports of observed outputs, errors, latency, and token usage.
Configuration checks run offline; Azure account setup and a live request are needed to establish
connectivity. No live-model performance is implied by passing software tests.

The evaluation workbench adds recorded comparisons, source inspection, saved reviewer assessments,
and explicitly enabled live evaluation jobs. The separate 12-case holdout dataset extends the
original scenarios without changing the two prompts. Job progress and review revisions persist
in evaluation-only SQLite. These are model evaluations, not agent execution or durable approval
of workflow actions. See [setup and commands](../README.md#foundry-case-preparation-pilot).

## Pharma lab

The [interactive lab](pharma-lab.md) adds read-only replays, multi-deployment benchmarking, local release decisions, a projected business case and simulated monitoring. A next study would compare blinded reviewer judgments, handling effort and follow-up burden on new cases.

## Milestone 3 — controlled execution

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

Still deferred: PA agent/autonomous loop, clinical rules, real healthcare APIs, actual message
delivery, full workflow evaluation, pipelines, app auth, and deployment.
