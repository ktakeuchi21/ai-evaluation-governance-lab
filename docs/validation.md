# Validation

## Evaluation workbench extension — October 10, 2026 UTC

Validated locally on Apple Silicon macOS. `make check`, `make test`, `make integration`,
and the production browser runner passed. The 15 Chromium tests include six evaluation flows:
source comparison, persisted assessment/reload/Governance, recorded-mode inference blocking,
service-error recovery, mobile layout/export, and proxy request validation. Review tests use a
disposable SQLite store; they do not populate the real workbench's human assessments.

API tests additionally verify idempotent concurrent starts, one active job, cancellation,
interrupted-job persistence without replay, process locking, source snapshots, import score
validation, and loopback/origin/body limits. All five service images rebuilt successfully and
all six Compose containers became healthy, preserving existing volumes.

The live UI ran both frozen prompts over the 12-case holdout: baseline passed 11/12 automatic
cases, grounded 12/12, with zero request/schema failures. A separate Foundry-native groundedness
run completed on two selected saved summaries. See [measured results and limitations](../evaluation/README.md).
These cloud observations are separate from software tests. Human usefulness and staff time savings
remain unmeasured. Desktop (1440px) and narrow (390px) layouts were visually checked; this is not
an accessibility certification or a cross-browser guarantee.

The repository contains pre-existing duplicate Python test files with ` 2` in their filenames.
Pytest currently discovers those copies; selected test totals therefore include duplicates.
They were preserved during this task. Local checks are not a remote GitHub Actions result.

## Historical Milestone 2 validation

Validated locally on Apple Silicon macOS on **2026-09-15**. Node.js 24.20.0, Python 3.13.15,
Docker Engine 29.8.0, Compose 5.5.1, and container PostgreSQL 17.11 were used.
Historical foundation evidence is retained in [Milestone 1 validation](milestone-1-validation.md).

## Automated checks passed

| Check                              | Observed result                                                                                                |
| ---------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `make check`                       | Ruff lint/format, strict mypy (40 source files), ESLint, frontend and browser-test TypeScript, Prettier passed |
| `make test`                        | 27 unit/contract tests passed                                                                                  |
| `make integration`                 | 19 real-Postgres integration/persistence tests passed                                                          |
| Browser runner / production build  | Next.js production build passed; 9 Chromium tests passed                                                       |
| OpenAPI export and type generation | Regenerated TypeScript was byte-identical to the current checked-in contract artifact                          |
| Docker                             | All five service images built successfully; all six Compose containers healthy on ARM64                        |

The integration tests create disposable databases and five real HTTP API processes. They exercise
case creation/context, all eligibility states and missing fixtures, no-delivery message recording
and retrieval, idempotent and concurrent retries, conflict rejection, GET safety, bounded pagination,
unknown records, repeatable migrations/seeds, checksum drift, safe reset/restoration/rollback, and
preservation of unrelated tables. Created cases and messages survive reseeding and all API restarts.
Unit tests cover timeouts, dependency failures, malformed/mismatched responses, and partial context.

The nine browser tests run against a separate production frontend, API processes, and disposable
database. Successful paths use real services; intercepted responses provide deterministic loading,
empty, failure, and uncertain-write cases. They verify disabled pending controls, reuse of the same
request ID after an uncertain write, stored receipt identity, mobile layout without horizontal
overflow, labeled fields, keyboard focus, and rejected unrelated/cross-origin/oversized requests.
The 375-pixel full-page screenshot was visually inspected. Broader browser engines and a formal
accessibility certification are outside this verification scope.

## Development environment and persistence

- Before initialization, the running `aieval` database had no application tables or user records.
- `docker compose up --build --wait --wait-timeout 180` built and started the updated services.
- `make migrate` and `make seed` each succeeded twice inside the orchestrator container.
- `make data-status` showed six patients, six document registrations, six documents, five eligibility
  fixtures, six cases, zero messages, and zero developer-created/modified records.
- The frontend's server-only proxy returned Demo Alpha's stored case, patient, and two documents.
- The actual in-app browser at port 3000 showed all six cases, then Alpha's documents and authored
  eligible result. The case remained draft. The synthetic-only disclaimer remained visible.
- All six Compose containers, including PostgreSQL, were restarted. A before/after HTTP comparison
  showed unchanged case/patient/document context, six cases, and healthy aggregate status.
- Automated message writes and reset tests used disposable databases. The developer database was
  initialized but never reset by tests. The local frontend and Compose environment remain available.

## Fixes found during verification

- Moved the case-list retry/pagination function out of an effect-local scope so it is callable by
  buttons and TypeScript builds successfully.
- Excluded `.next-verification` generated output from source linting, matching the existing `.next`
  exclusion. Source checks remain enabled.
- Corrected the proxy origin check to account for NextURL normalizing loopback IPs to localhost.
  Valid 127.0.0.1 writes pass; actual cross-origin writes still fail.
- Scoped browser alert assertions to main content to avoid matching Next.js's route announcer.
- Added the repository root to pytest's import path so the documented console-entry commands can
  import the administrative/test scripts, as well as the original `python -m pytest` invocation.
- Locked reset tables before checking developer records, preventing concurrent writes from bypassing
  that check. Restore failure is tested to roll back the entire reset.

## Reproduce

From the repository root, with Docker Desktop running:

```bash
docker compose up --build --wait --wait-timeout 180
make migrate
make seed
make data-status
uv sync --locked
npm ci
make check
make test
make integration
npx playwright install chromium
make browser-test
npm run dev
```

The browser runner performs its own production build into `.next-verification`, preserving the
regular dev output. A standalone `npm run build` uses `.next`; stop a dev server using that output
before building there. Test setup, DSN overrides, cleanup, and Linux browser dependencies are
explained in [tests/README.md](../tests/README.md). Reset commands are in the
[root README](../README.md#reset-to-the-baseline), and destructive tests use temporary databases.

## Limits and environment notes

- GitHub Actions was updated with migrations, repeated seeds, packaged API checks, isolated
  integration tests, browser tests, and failure artifacts. It has **not run remotely** because this
  repository was not pushed. Local execution is not represented as a GitHub CI result.
- Two upstream Starlette/AnyIO deprecation warnings appear in pytest; no warnings are suppressed.
  Playwright reports a harmless NO_COLOR/FORCE_COLOR environment warning.
- This Mac's tool environment can mark editable `.pth` files hidden, preventing imports. Clearing
  the flag immediately before the test process restores them. If encountered in a terminal:
  `chflags nohidden .venv/lib/python3.13/site-packages/*.pth`. Container imports are unaffected.
  The local uv executable is available at `.tools/bin/uv`; add `.tools/bin` to PATH if uv is not
  installed globally. These environment adjustments do not bypass source checks.
- Next.js uses its supported Webpack path because Turbopack's internal port binding failed in the
  original setup environment. ESLint 9 remains pinned for the bundled React plugin.
- Schema ownership uses a shared development role, not isolated database grants. No authentication,
  production exposure, PHI detection, or regulatory-compliance claim is made.
- The message form retains retry identity only within its mounted page. Receipts persist and can be
  retrieved by API; a message-history UI and durable drafts are deferred.
- No PA agent, live model call, evaluation scoring, Databricks pipeline, MLflow export, or actual
  message delivery was implemented or performed.
