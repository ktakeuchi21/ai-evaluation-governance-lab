from fastapi import FastAPI, HTTPException
from lab_storage.database import Database, register_database_errors
from shared_models.domain import HealthResponse, SyntheticId
from shared_models.workspace import DocumentList

from document_simulator.repository import DocumentRepository


def create_app(database: Database | None = None) -> FastAPI:
    app = FastAPI(title="Synthetic document simulator", version="0.2.0")
    app.state.repository = DocumentRepository(database or Database())
    register_database_errors(app)

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(service="document-simulator")

    @app.get("/patients/{patient_id}/documents", response_model=DocumentList)
    async def domain(patient_id: SyntheticId) -> DocumentList:
        result: DocumentList | None = await app.state.repository.get(patient_id)
        if result is None:
            raise HTTPException(404, "Patient is not registered in the document simulator.")
        return result

    return app


app = create_app()
