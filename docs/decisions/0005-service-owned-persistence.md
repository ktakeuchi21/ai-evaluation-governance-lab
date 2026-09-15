# ADR 0005: Service-owned schemas and explicit SQL migrations

- Status: Accepted for Milestone 2.
- Context: Simulators need durable authored state while remaining independently callable services.
  One PostgreSQL instance is sufficient for local development.
- Decision: Use `orchestrator`, `ehr`, `documents`, `payer`, and `communications` schemas. Runtime
  repositories operate only in their owned schema. Cross-service reads use HTTP, with no cross-schema
  joins or foreign keys. Documents owns a patient registry for meaningful empty-list semantics.
- Contracts: Shared Pydantic models define HTTP/value shapes; service SQL repositories define storage.
  The small `lab-storage` package centralizes bounded connection lifetime and safe 503 errors.
- Migrations: Keep ordered SQL files under each service. A local admin command transactionally applies
  unapplied files and records checksums in each schema. Changed applied files fail; add new migrations
  for future changes. No automatic request-time DDL or down-migration system is introduced.
- Tradeoffs: One connection per operation keeps lifetime and rollback explicit at small lab scale.
  A shared local role simplifies development but does not enforce schema isolation with database grants.
  Pools, service roles, and migration frameworks can follow a demonstrated need.
- Administration: Migration and fixture commands are the explicit exception to service ownership and
  may touch all owned tables. They never become general runtime access paths.
- Hosting boundary: Standard Postgres DSNs remain supported. Guarded reset is deliberately local-only.
- Relationship: Extends ADR 0002 with operational persistence; analytics/event export remains deferred.
