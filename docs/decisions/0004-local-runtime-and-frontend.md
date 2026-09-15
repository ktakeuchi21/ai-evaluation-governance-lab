# ADR 0004: Containerized backends and a separate Next.js development server

- Status: Accepted
- Decision: Compose runs Postgres and five API containers. Next.js runs through npm on the host.
  Use Python 3.13, Node 24, native multi-architecture base images, and no fixed container names.
- Reason: This keeps Apple Silicon development understandable and frontend hot reload immediate.
- Consequence: Backend edits require a rebuild in the basic Compose path. An optional native
  runner supports Python iteration. Alternate checkouts need distinct Compose project names
  and published ports. This milestone has no deployment infrastructure.
- UI contract: Generate TypeScript definitions from the orchestrator's OpenAPI schema and
  detect drift in CI. The shell shows observed status without invented run counts or metrics.
- Tool compatibility: Use Next.js's supported Webpack option for development/builds because
  Turbopack's CSS compiler subprocess cannot bind its internal port in the setup sandbox.
  Pin ESLint 9 while the bundled React lint plugin still requires its rule API.
