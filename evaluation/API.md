# Local evaluation service

The evaluation workbench is a separate FastAPI process bound to
`127.0.0.1:8005`. It reads versioned authored datasets and recorded result files.
It never queries or writes the lab's PostgreSQL simulator schemas. The Cases
application continues to use its independent runtime services.

## Persistence exception

The workbench owns `output/evaluation/evaluation.sqlite3`, which is ignored by Git.
This small SQLite database is a bounded local evaluation exception to the runtime
PostgreSQL architecture. It stores imported run snapshots, each live case result,
job progress, and reviewer assessments. Sources and expected answers are retained
with each run, so later dataset changes do not replace its evidence. The original
JSON reports and bundled recorded copies are never modified.
Run details expose their selected case list from that same immutable snapshot.

A process lock prevents a second service instance from taking over the database.
The database also permits at most one queued/running job. Each start request has a
unique client request ID: the same request returns its existing job; conflicting
reuse returns HTTP 409. Refreshing the page only reads progress.

After shutdown or a crash, unfinished jobs become `interrupted`. They are never
resumed or replayed automatically. Completed case results remain available. A
cancelled or interrupted Azure request may already have incurred cost even if its
response was not received; partial totals are not a complete bill.
Each attempted case is committed before contacting the provider. Started and
completed counts remain distinct; an unresolved current-case ID survives interruption.

## Recorded and live modes

By default, startup imports valid reports from ignored `output/foundry/` and
bundled `evaluation/recorded/`. Import requires the exact dataset hash and the
expected prompt text/hash for every case. Unrecognized reports are skipped.
Automatic checks and the summary are recomputed from the stored outputs and must
match the imported report. This validates scoring consistency, not the authenticity
of an external model response or the factual quality of its free-text summary.
Opening results, saving human assessments, and reading configuration make no
model calls. Configuration validity is not proof that Azure is connected.

Live jobs additionally require the server's explicit `EVALUATION_ENABLE_LIVE=1`,
`EVALUATION_PRICE_PROFILE=gpt5mini-2025-08-07-westus3`, a valid Foundry configuration,
and deployment name `case-prep-mini`. A user then submits an acknowledged start
request. The server accepts only the two bundled dataset versions and two fixed
prompt variants, at most 24 cases, and at most 4096 output tokens per request.
Each case is attempted once. Infrastructure failures stop the remaining run.

The cost display uses the named GPT-5-mini pricing profile and observed token
counts when available. Planning estimates allow for prompt bytes, schema, framing,
and the selected output-token ceiling. These estimates are not Azure spending
caps or invoices and do not verify that a deployment was reassigned to another
model. The raw report's original cost field remains unset.

## HTTP boundary

The API rejects non-loopback peers and Host values outside its configured local
port. It has no permissive CORS policy. Every write requires JSON content, a body
of at most 32 KiB, an exact matching local Origin, and `X-Evaluation-Local: 1`.
The Next.js proxy independently checks the browser's same origin, then forwards
only the allowed API paths with the backend's local origin and trusted header.
IDs, variants, limits, review enums, and field sizes are strictly validated. There
is no user-supplied path, URL, command, model, or credential in a start request.

This boundary protects against web-origin requests and DNS rebinding. It is a
single-user local tool, not authentication against other programs on the same
computer, and must not be exposed through a public reverse proxy.

## Contracts

`api_models.py` defines the response contracts; `/openapi.json` exposes their JSON
schemas. Paths are relative to `http://127.0.0.1:8005`:

| Method | Path                                    | Result                                                    |
| ------ | --------------------------------------- | --------------------------------------------------------- |
| GET    | `/config`                               | Datasets, prompts, readiness, limits, pricing, active job |
| GET    | `/datasets/{version}`                   | Authored dataset and its source hash                      |
| GET    | `/runs`                                 | Recorded/live run cards and review counts                 |
| GET    | `/runs/{run_id}`                        | Full report, provenance, and separate reviews             |
| GET    | `/runs/{run_id}/cases/{case_id}`        | Sources, expectations, result, review                     |
| GET    | `/runs/{run_id}/reviews`                | Saved human assessments                                   |
| PUT    | `/runs/{run_id}/cases/{case_id}/review` | Save or revise one assessment                             |
| POST   | `/jobs`                                 | Start one bounded, acknowledged run idempotently          |
| GET    | `/jobs/{job_id}`                        | Durable progress and terminal state                       |
| POST   | `/jobs/{job_id}/cancel`                 | Cancel remaining local work                               |

Review time is explicitly optional and labeled
`browser_stopwatch_unverified`; it is not evidence of time savings. Human verdicts
remain separate from automatic checks and never rewrite model outputs or scores.
