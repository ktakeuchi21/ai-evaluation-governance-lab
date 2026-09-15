# Databricks / MLflow preparation

No account, credentials, SDK, cluster, or tracking server is required or contacted by this milestone.
The orchestrator's `ExecutionEventSink` protocol is the future export boundary; its default
implementation discards events. Supplying environment values only changes configuration status.

## Proposed data layers

```mermaid
flowchart TD
  Events["Raw execution events"] --> Bronze["Bronze: append-only raw payloads"]
  Bronze --> Silver["Silver: normalized cases, runs, calls, usage"]
  Silver --> Evaluation["Independent evaluation jobs"]
  Evaluation --> Gold["Gold: evaluation + operational metrics"]
  Gold --> Dashboards["Dashboards / model comparisons"]
```

- **Bronze:** future immutable event envelope (event ID, event type, schema version, event time,
  ingestion time, run/case correlation IDs, synthetic marker, source, raw JSON).
- **Silver:** typed records and normalized traces, preserving agent/model/dataset versions.
  Retries must be deduplicated by stable event/record IDs. Late completion events update
  normalized records without rewriting raw history.
- **Gold:** task outcomes, tool correctness, escalation, compliance, unsafe action and
  hallucination measures, latency, tokens, cost, reliability, and regression by version.

These are design intentions. There is no exporter, retry queue, ingestion job, Delta pipeline,
evaluation job, or dashboard implementation yet.

## Anticipated datasets

| Table              | Future owner / purpose                                          |
| ------------------ | --------------------------------------------------------------- |
| cases              | Synthetic operational case snapshots                            |
| agent_runs         | Versioned execution lifecycle                                   |
| tool_calls         | Tool arguments/results and outcome/timing                       |
| evaluation_results | Independent metric results keyed by run                         |
| model_usage        | Observed token counts, provider/model, pricing version and cost |

[schemas/expected_tables.sql](schemas/expected_tables.sql) is a proposed Delta DDL sketch,
not a Postgres migration or automatic initialization script. No process executes it.
UUIDs are represented as strings, timestamps use UTC, and arbitrary JSON payloads are
serialized as strings initially. Schema evolution and retention remain future decisions.
Model costs/usage must stay null until observed/calculated from actual versioned data.

## Optional configuration and future adapters

- `DATABRICKS_HOST` and `DATABRICKS_TOKEN`: reserved for a future Databricks adapter.
- `MLFLOW_TRACKING_URI`: reserved for future experiment/tracing storage, potentially local.
- Omitted configuration: disabled. Present configuration: configured, not connected.
- Before enabling export, define event schema/versioning, idempotency, retries, explicit
  opt-in, synthetic-only validation, access controls, and local failure behavior.
- MLflow will correlate experiments/traces with run IDs; independent evaluation will consume
  recorded traces and persist its own results.

No real healthcare data or proprietary employer/client content belongs in any layer.
