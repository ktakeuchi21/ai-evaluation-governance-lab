from typing import Literal

from fastapi import FastAPI
from shared_models.domain import Contract, HealthResponse, SyntheticId

app = FastAPI(
    title="Payer simulator",
    version="0.1.0",
    description="Synthetic-only placeholder. No production integration.",
)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(service="payer-simulator")


class EligibilityRequest(Contract):
    patient_id: SyntheticId


class EligibilityResponse(Contract):
    patient_id: SyntheticId
    eligibility: Literal["unknown"] = "unknown"
    synthetic: Literal[True] = True
    message: str = "Synthetic placeholder; no coverage determination performed."


@app.post("/eligibility/check", response_model=EligibilityResponse)
async def check_eligibility(request: EligibilityRequest) -> EligibilityResponse:
    return EligibilityResponse(patient_id=request.patient_id)
