from fastapi import FastAPI
from lab_storage.database import Database, register_database_errors
from shared_models.domain import HealthResponse
from shared_models.workspace import EligibilityRequest, EligibilityResponse

from payer_simulator.repository import EligibilityRepository


def create_app(database: Database | None = None) -> FastAPI:
    app = FastAPI(title="Synthetic payer simulator", version="0.2.0")
    app.state.repository = EligibilityRepository(database or Database())
    register_database_errors(app)

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(service="payer-simulator")

    @app.post("/eligibility/check", response_model=EligibilityResponse)
    async def domain(request: EligibilityRequest) -> EligibilityResponse:
        result: EligibilityResponse = await app.state.repository.get(request.patient_id)
        return result

    return app


app = create_app()
