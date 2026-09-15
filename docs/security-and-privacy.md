# Security and privacy boundaries

This is a personal educational and portfolio project using **synthetic data only**.

- No PHI, real patient information, real payer credentials, or healthcare-system credentials.
- No production healthcare integrations.
- No employer or client proprietary information.
- No real email, SMS, calls, faxes, or outbound healthcare communications.
- Never paste real records into fixtures, prompts, message bodies, traces, notebooks, or logs.
- Keep provider/cloud credentials in ignored local environment configuration only when a later
  explicitly requested integration requires them. Leave all optional keys blank in Milestone 2.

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
Pydantic secret fields. Provider key placeholders are unused, and no remote provider SDK is present.
`.env` files are ignored by Git and excluded from Docker build contexts.

Before sharing changes, inspect the Git diff and confirm fixtures and logs contain only synthetic
information. These project rules are not a compliance certification.
