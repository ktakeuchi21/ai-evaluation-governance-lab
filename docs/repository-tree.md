# Final repository tree

Project: **AI Evaluation & Governance Lab**. The existing workspace is the repository root.
Generated dependencies, caches, Git internals, and build outputs are excluded.

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── apps/
│   └── web/
│       ├── src/
│       │   ├── app/
│       │   │   ├── cases/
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
│       │   │   ├── navigation.tsx
│       │   │   ├── placeholder.tsx
│       │   │   └── refresh-button.tsx
│       │   └── lib/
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
│   │   └── 0004-local-runtime-and-frontend.md
│   ├── architecture.md
│   ├── repository-tree.md
│   ├── roadmap.md
│   ├── security-and-privacy.md
│   └── validation.md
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
│   └── shared-models/
│       ├── src/
│       │   └── shared_models/
│       │       ├── __init__.py
│       │       ├── domain.py
│       │       └── py.typed
│       ├── README.md
│       └── pyproject.toml
├── scripts/
│   ├── dev_services.py
│   └── export_openapi.py
├── services/
│   ├── communications-simulator/
│   │   ├── src/
│   │   │   └── communications_simulator/
│   │   │       ├── __init__.py
│   │   │       ├── main.py
│   │   │       └── py.typed
│   │   └── pyproject.toml
│   ├── document-simulator/
│   │   ├── src/
│   │   │   └── document_simulator/
│   │   │       ├── __init__.py
│   │   │       ├── main.py
│   │   │       └── py.typed
│   │   └── pyproject.toml
│   ├── ehr-simulator/
│   │   ├── src/
│   │   │   └── ehr_simulator/
│   │   │       ├── __init__.py
│   │   │       ├── main.py
│   │   │       └── py.typed
│   │   └── pyproject.toml
│   ├── orchestrator/
│   │   ├── src/
│   │   │   └── orchestrator/
│   │   │       ├── __init__.py
│   │   │       ├── config.py
│   │   │       ├── database.py
│   │   │       ├── integrations.py
│   │   │       ├── main.py
│   │   │       └── py.typed
│   │   └── pyproject.toml
│   └── payer-simulator/
│       ├── src/
│       │   └── payer_simulator/
│       │       ├── __init__.py
│       │       ├── main.py
│       │       └── py.typed
│       └── pyproject.toml
├── tests/
│   ├── README.md
│   ├── test_ai_gateway.py
│   ├── test_integration.py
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
├── pyproject.toml
└── uv.lock
```
