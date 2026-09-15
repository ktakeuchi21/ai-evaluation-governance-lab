from uuid import UUID

from fastapi import FastAPI, HTTPException
from lab_storage.database import Database, register_database_errors
from shared_models.domain import HealthResponse
from shared_models.workspace import MessageRecord, MessageRequest

from communications_simulator.repository import MessageRepository, RequestConflict


def create_app(database: Database | None = None) -> FastAPI:
    app = FastAPI(title="Synthetic communications simulator", version="0.2.0")
    app.state.repository = MessageRepository(database or Database())
    register_database_errors(app)

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(service="communications-simulator")

    @app.post("/messages", response_model=MessageRecord, status_code=202)
    async def record_message(request: MessageRequest) -> MessageRecord:
        try:
            result: MessageRecord = await app.state.repository.record(request)
            return result
        except RequestConflict as error:
            raise HTTPException(409, str(error)) from error

    @app.get("/messages/{message_id}", response_model=MessageRecord)
    async def message(message_id: UUID) -> MessageRecord:
        result: MessageRecord | None = await app.state.repository.get(message_id)
        if result is None:
            raise HTTPException(404, "Synthetic message not found.")
        return result

    return app


app = create_app()
