from datetime import date

from fastapi import FastAPI
from shared_models.domain import HealthResponse, SyntheticId, SyntheticPatient

app = FastAPI(
    title="Ehr simulator",
    version="0.1.0",
    description="Synthetic-only placeholder. No production integration.",
)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(service="ehr-simulator")


@app.get("/patients/{patient_id}", response_model=SyntheticPatient)
async def patient(patient_id: SyntheticId) -> SyntheticPatient:
    return SyntheticPatient(
        patient_id=patient_id,
        first_name="Synthetic",
        last_name="Patient",
        date_of_birth=date(1990, 1, 1),
    )
