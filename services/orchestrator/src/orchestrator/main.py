import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import httpx
import psycopg
from ai_gateway.provider import AISettings, create_provider
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from lab_storage.database import register_database_errors
from pydantic import ValidationError
from shared_models.domain import ComponentStatus, HealthResponse, SystemStatus

from orchestrator.cases import router as cases_router
from orchestrator.config import Settings
from orchestrator.database import Database
from orchestrator.integrations import DisabledEventSink, integration_status
from orchestrator.repository import CaseRepository
from orchestrator.simulators import DependencyFailure, Simulators


def create_app(
    settings: Settings | None = None,
    ai_settings: AISettings | None = None,
    *,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    config = settings or Settings()
    ai_config = ai_settings or AISettings()
    database = Database(config.database_url.get_secret_value(), config.health_timeout_seconds)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            timeout=config.health_timeout_seconds, transport=http_transport
        ) as client:
            app.state.http_client = client
            app.state.simulators = Simulators(client, config)
            yield

    app = FastAPI(
        title="AI Evaluation & Governance Lab — Orchestrator",
        version="0.1.0",
        description="Personal educational sandbox. Synthetic data only; no PA agent yet.",
        lifespan=lifespan,
    )
    app.state.database = database
    app.state.case_repository = CaseRepository(database)
    register_database_errors(app)
    app.include_router(cases_router)

    @app.exception_handler(DependencyFailure)
    async def dependency_error(request: Request, error: DependencyFailure) -> JSONResponse:
        return JSONResponse(status_code=error.status_code, content={"detail": error.detail})

    app.state.event_sink = DisabledEventSink()
    app.state.ai_provider = create_provider(ai_config) if ai_config.provider == "mock" else None

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        # Liveness is separate from dependency readiness.
        return HealthResponse(service="orchestrator")

    async def simulator_health(name: str, url: str) -> ComponentStatus:
        try:
            response = await app.state.http_client.get(f"{url.rstrip('/')}/health")
            response.raise_for_status()
            payload = HealthResponse.model_validate(response.json())
            if payload.service != name:
                return ComponentStatus(status="unavailable", detail="Unexpected service identity.")
            return ComponentStatus(status="healthy", detail="Health endpoint responded.")
        except (httpx.HTTPError, ValueError, ValidationError):
            return ComponentStatus(status="unavailable", detail="Health check failed.")

    async def database_health() -> ComponentStatus:
        try:
            await app.state.database.ping()
            return ComponentStatus(status="healthy", detail="PostgreSQL SELECT 1 succeeded.")
        except (psycopg.Error, TimeoutError, RuntimeError):
            # Never return exception text, DSNs, credentials, or response bodies.
            return ComponentStatus(status="unavailable", detail="Database connection failed.")

    @app.get("/system/status", response_model=SystemStatus)
    async def system_status() -> SystemStatus:
        names = list(config.simulator_urls)
        results = await asyncio.gather(
            database_health(),
            *(simulator_health(name, url) for name, url in config.simulator_urls.items()),
        )
        db_status, *simulator_statuses = results
        services = dict(zip(names, simulator_statuses, strict=True))
        services["orchestrator"] = ComponentStatus(
            status="healthy", detail="Orchestrator is responding."
        )
        if ai_config.provider == "azure_foundry":
            provider = ComponentStatus(
                status="disabled",
                detail=(
                    "Case operations do not invoke models; "
                    "the evaluation service reports its own connection."
                ),
            )
        else:
            provider = ComponentStatus(
                status="mock" if ai_config.provider == "mock" else "not_implemented",
                detail=f"{ai_config.provider} / {ai_config.model}. "
                + (
                    "Local deterministic mock."
                    if ai_config.provider == "mock"
                    else "Adapter deferred."
                ),
            )
        databricks, mlflow = integration_status(config)
        healthy = all(item.status == "healthy" for item in results)
        return SystemStatus(
            status="healthy" if healthy and provider.status == "mock" else "degraded",
            checked_at=datetime.now(UTC),
            services=services,
            database=db_status,
            ai_provider=provider,
            databricks=databricks,
            mlflow=mlflow,
        )

    return app


app = create_app()
