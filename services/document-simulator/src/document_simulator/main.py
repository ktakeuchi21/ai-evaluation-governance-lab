from typing import Literal

from fastapi import FastAPI
from shared_models.domain import Contract, HealthResponse, SyntheticId

app = FastAPI(
    title="Document simulator",
    version="0.1.0",
    description="Synthetic-only placeholder. No production integration.",
)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(service="document-simulator")


class Document(Contract):
    document_id: str
    title: str
    status: Literal["placeholder"] = "placeholder"


class DocumentList(Contract):
    patient_id: SyntheticId
    synthetic: Literal[True] = True
    documents: list[Document]


@app.get("/patients/{patient_id}/documents", response_model=DocumentList)
async def documents(patient_id: SyntheticId) -> DocumentList:
    return DocumentList(
        patient_id=patient_id,
        documents=[
            Document(document_id="syn-document-001", title="Synthetic referral placeholder")
        ],
    )
