from fastapi import FastAPI, HTTPException
from lab_storage.database import Database, register_database_errors
from shared_models.domain import HealthResponse, SyntheticId
from shared_models.workspace import PatientRecord

from ehr_simulator.repository import PatientRepository


def create_app(database: Database | None = None) -> FastAPI:
    app = FastAPI(title="Synthetic ehr simulator", version="0.2.0")
    app.state.repository = PatientRepository(database or Database())
    register_database_errors(app)

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(service="ehr-simulator")

    @app.get("/patients/{patient_id}", response_model=PatientRecord)
    async def domain(patient_id: SyntheticId) -> PatientRecord:
        result: PatientRecord | None = await app.state.repository.get(patient_id)
        if result is None:
            raise HTTPException(404, "Synthetic patient not found.")
        return result

    return app


app = create_app()
