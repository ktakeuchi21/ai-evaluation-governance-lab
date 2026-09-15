# Complete repository tree

AI Evaluation & Governance Lab, Milestone 2. Generated dependencies, caches, secrets, Git internals,
and build/test artifacts are excluded. The existing workspace is the repository root.

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── apps/
│   └── web/
│       ├── src/
│       │   ├── app/
│       │   │   ├── api/
│       │   │   │   └── cases/
│       │   │   │       └── [[...segments]]/
│       │   │   │           └── route.ts
│       │   │   ├── cases/
│       │   │   │   ├── [caseId]/
│       │   │   │   │   └── page.tsx
│       │   │   │   └── page.tsx
│       │   │   ├── evaluations/
│       │   │   │   └── page.tsx
│       │   │   ├── governance/
│       │   │   │   └── page.tsx
│       │   │   ├── runs/
│       │   │   │   └── page.tsx
│       │   │   ├── error.tsx
│       │   │   ├── globals.css
│       │   │   ├── layout.tsx
│       │   │   ├── loading.tsx
│       │   │   └── page.tsx
│       │   ├── components/
│       │   │   ├── case-detail.tsx
│       │   │   ├── cases-list.tsx
│       │   │   ├── navigation.tsx
│       │   │   ├── placeholder.tsx
│       │   │   └── refresh-button.tsx
│       │   └── lib/
│       │       ├── cases.ts
│       │       ├── schema.d.ts
│       │       └── status.ts
│       ├── AGENTS.md
│       ├── CLAUDE.md
│       ├── eslint.config.mjs
│       ├── next-env.d.ts
│       ├── next.config.mjs
│       ├── package.json
│       ├── postcss.config.mjs
│       └── tsconfig.json
├── databricks/
│   ├── notebooks/
│   │   └── README.md
│   ├── schemas/
│   │   └── expected_tables.sql
│   └── README.md
├── docs/
│   ├── decisions/
│   │   ├── 0001-monorepo-and-service-boundaries.md
│   │   ├── 0002-operational-and-analytical-state.md
│   │   ├── 0003-models-evaluation-and-human-control.md
│   │   ├── 0004-local-runtime-and-frontend.md
│   │   ├── 0005-service-owned-persistence.md
│   │   └── 0006-fixtures-reset-and-message-idempotency.md
│   ├── architecture.md
│   ├── milestone-1-validation.md
│   ├── milestone-2-checklist.md
│   ├── repository-tree.md
│   ├── roadmap.md
│   ├── security-and-privacy.md
│   └── validation.md
├── e2e/
│   └── cases.spec.ts
├── evaluation/
│   ├── datasets/
│   │   └── README.md
│   ├── evaluators/
│   │   └── README.md
│   ├── experiments/
│   │   └── README.md
│   ├── notebooks/
│   │   └── README.md
│   └── README.md
├── fixtures/
│   ├── README.md
│   └── synthetic-v1.json
├── infrastructure/
│   └── docker/
│       └── python.Dockerfile
├── packages/
│   ├── ai-gateway/
│   │   ├── src/
│   │   │   └── ai_gateway/
│   │   │       ├── __init__.py
│   │   │       ├── provider.py
│   │   │       └── py.typed
│   │   ├── README.md
│   │   └── pyproject.toml
│   ├── lab-storage/
│   │   ├── src/
│   │   │   └── lab_storage/
│   │   │       ├── __init__.py
│   │   │       ├── database.py
│   │   │       └── py.typed
│   │   ├── README.md
│   │   └── pyproject.toml
│   └── shared-models/
│       ├── src/
│       │   └── shared_models/
│       │       ├── __init__.py
│       │       ├── domain.py
│       │       ├── py.typed
│       │       └── workspace.py
│       ├── README.md
│       └── pyproject.toml
├── scripts/
│   ├── __init__.py
│   ├── browser_tests.py
│   ├── dev_services.py
│   ├── export_openapi.py
│   ├── manage_data.py
│   └── test_stack.py
├── services/
│   ├── communications-simulator/
│   │   ├── src/
│   │   │   └── communications_simulator/
│   │   │       ├── migrations/
│   │   │       │   └── 001_initial.sql
│   │   │       ├── __init__.py
│   │   │       ├── main.py
│   │   │       ├── py.typed
│   │   │       └── repository.py
│   │   └── pyproject.toml
│   ├── document-simulator/
│   │   ├── src/
│   │   │   └── document_simulator/
│   │   │       ├── migrations/
│   │   │       │   └── 001_initial.sql
│   │   │       ├── __init__.py
│   │   │       ├── main.py
│   │   │       ├── py.typed
│   │   │       └── repository.py
│   │   └── pyproject.toml
│   ├── ehr-simulator/
│   │   ├── src/
│   │   │   └── ehr_simulator/
│   │   │       ├── migrations/
│   │   │       │   └── 001_initial.sql
│   │   │       ├── __init__.py
│   │   │       ├── main.py
│   │   │       ├── py.typed
│   │   │       └── repository.py
│   │   └── pyproject.toml
│   ├── orchestrator/
│   │   ├── src/
│   │   │   └── orchestrator/
│   │   │       ├── migrations/
│   │   │       │   └── 001_initial.sql
│   │   │       ├── __init__.py
│   │   │       ├── cases.py
│   │   │       ├── config.py
│   │   │       ├── database.py
│   │   │       ├── integrations.py
│   │   │       ├── main.py
│   │   │       ├── py.typed
│   │   │       ├── repository.py
│   │   │       └── simulators.py
│   │   └── pyproject.toml
│   └── payer-simulator/
│       ├── src/
│       │   └── payer_simulator/
│       │       ├── migrations/
│       │       │   └── 001_initial.sql
│       │       ├── __init__.py
│       │       ├── main.py
│       │       ├── py.typed
│       │       └── repository.py
│       └── pyproject.toml
├── tests/
│   ├── README.md
│   ├── conftest.py
│   ├── test_ai_gateway.py
│   ├── test_case_api.py
│   ├── test_integration.py
│   ├── test_persistence.py
│   ├── test_services.py
│   └── test_status.py
├── .dockerignore
├── .editorconfig
├── .env.example
├── .gitignore
├── .nvmrc
├── .pre-commit-config.yaml
├── .prettierignore
├── .prettierrc.json
├── .python-version
├── Makefile
├── README.md
├── docker-compose.yml
├── package-lock.json
├── package.json
├── playwright.config.ts
├── pyproject.toml
├── tsconfig.tests.json
└── uv.lock
```
