# ADR 0001: Monorepo with independent Python services

- Status: Accepted
- Decision: Use the existing repository root, npm workspaces for Next.js, and a uv workspace
  for independently packaged FastAPI services and shared libraries.
- Reason: One change can evolve shared contracts and consumers together while preserving
  real HTTP service boundaries. Each simulator remains separately runnable and installable.
- Consequence: One Python lockfile coordinates versions. The Docker build accepts a service
  package name so each container installs only its required dependencies.
- Scope: No orchestrator framework, message broker, or platform-specific deployment is needed.
