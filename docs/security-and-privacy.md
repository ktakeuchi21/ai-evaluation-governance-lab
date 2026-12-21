# Security and privacy boundaries

This is a personal educational and portfolio project using **synthetic data only**.

- No PHI, real patient information, real payer credentials, or healthcare-system credentials.
- No production healthcare integrations.
- No employer or client proprietary information.
- No real email, SMS, calls, faxes, or outbound healthcare communications.
- Never paste real records into fixtures, prompts, message bodies, traces, notebooks, or logs.
- Keep provider/cloud credentials in ignored local environment configuration only when an
  explicitly requested integration requires them. The Foundry pilot uses Azure CLI sign-in;
  optional API key placeholders remain unused.

The `syn-` identifier rule and synthetic flags distinguish fixtures; they cannot detect
real information typed into a field. There is no automatic PHI classification or de-identification.
The communications service persists message bodies in local PostgreSQL, so these must be invented
demo content. It does not log their content or deliver messages. Receipts and a database constraint
keep delivered=false. Reset intentionally removes recorded synthetic messages only with its guards.

Compose publishes ports to localhost, APIs have no authentication, and local database defaults
are public development-only values. The services are not hardened for public deployment.
Future exposure requires authentication, authorization, secret management, bounded requests,
log retention, and a reviewed threat model.

No credentials are returned through health/status. The database DSN and Databricks token use
Pydantic secret fields. Provider key placeholders are unused. The Foundry SDK is available only
through an explicit CLI request or an acknowledged evaluation job on the separately enabled local
service. Browsing reports, saving assessments, and health requests never invoke it. Azure CLI
manages the local sign-in token cache. `.env` files are ignored by Git and excluded
from Docker build contexts.

The optional Foundry pilot sends authored synthetic prompts to the configured Azure project when
`--live` is supplied or the enabled Runs form submits a bounded job. CLI reports retain synthetic
outputs in ignored `output/foundry/`; the web service stores snapshots and reviews in ignored
`output/evaluation/`. Bundled reports are sanitized copies for reproducible offline review. Review reports
before sharing. The adapter requests `store=False`, which does not override Azure service logging
or retention. It exposes sanitized errors, bounds each request, and has no tool execution or case
write capability. A model's `human_review_required` output and an evaluator's check are descriptive;
they do not implement a durable approval workflow or authorize any action.

The evaluation service rejects non-loopback access and requires same-origin, bounded JSON writes
through its allowlisted proxy. It is a local single-user tool; these checks do not authenticate
other local programs. Keep port 8005 private. Saving a review records the latest assessment with a
revision, not a deployment approval or an append-only audit log. See [API boundaries](../evaluation/API.md).

Before sharing changes, inspect the Git diff and confirm fixtures and logs contain only synthetic
information. These project rules are not a compliance certification.
