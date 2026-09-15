# ADR 0006: Reproducible fixtures, guarded reset, and idempotent messages

- Status: Accepted for Milestone 2.
- Fixtures: Check in six explicitly invented scenarios as version `synthetic-v1`, with fixed IDs and
  timestamps. Seed inserts missing rows, skips equal records, and transactionally rejects conflicts.
  Developer-created records are preserved. No medical or coverage judgment generates a fixture.
- Reset: Require `--confirm-reset`, a local target named `lab` or `lab_test_<hex>`, and a matching
  project/database/local-purpose marker. Reset checks host and any hostaddr before connecting.
  It also requires `--allow-user-records` if created/modified rows exist. Owned tables are locked before
  that check, preventing a concurrent API write from slipping past it. Truncate and reseed share a
  transaction, without CASCADE. Unrelated data and volumes remain outside the operation.
- Tests: Generate the disposable database name within the test runner and drop only that generated
  name. Destructive tests never run against the developer database. The admin role requires permission
  to create databases. Tests do not accept a preexisting domain database as their write target.
- Messages: Use a required UUID `request_id`, unique in the communications database. A replay returns
  the same persisted receipt only when the complete request matches; changed content returns 409.
  Database conflict handling covers concurrent requests. Message delivery remains false by constraint.
- Uncertain outcomes: No blind retry of POST occurs. Callers retry manually with the same request ID
  because a timeout may follow a commit. The UI retains the ID for unchanged input within its mounted
  page; it does not persist that state across navigation/reload. Durable draft/history UI is deferred.
- Tradeoffs: Local reset intentionally refuses custom or hosted database names. This small milestone
  has no real delivery, outbox, broker, administrative web UI, or generalized workflow engine.
