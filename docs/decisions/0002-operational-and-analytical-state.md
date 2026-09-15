# ADR 0002: Separate operational persistence and analytical integrations

- Status: Accepted
- Decision: Use standard psycopg Postgres DSNs for operational persistence and a separate
  execution-event sink protocol for future Databricks/MLflow integrations.
- Reason: Runtime coordination should not depend on cloud analytics availability.
  A hosted Postgres DSN can later replace the local database without changing domain logic.
- Consequence: Milestone 1 only pings Postgres. Domain persistence, migrations, durable event
  export, and analytical pipelines wait for concrete state/trace requirements.
- Limitation: The default event sink is intentionally disabled and does not retain events.

- Milestone 2 update: ADR 0005 adds service-owned operational schemas, repositories, and migrations.
  Durable event export and analytical pipelines remain deferred.
