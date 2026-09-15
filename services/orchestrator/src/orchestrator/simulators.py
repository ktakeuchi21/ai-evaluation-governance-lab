import asyncio
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError
from shared_models.workspace import (
    DocumentContext,
    DocumentList,
    EligibilityResponse,
    MessageRecord,
    MessageRequest,
    PatientContext,
    PatientRecord,
)

from orchestrator.config import Settings


class DependencyFailure(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


class Simulators:
    def __init__(self, client: httpx.AsyncClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings
        self._slots = asyncio.Semaphore(8)

    async def request[T: BaseModel](
        self,
        method: str,
        origin: str,
        path: str,
        schema: type[T],
        payload: dict[str, Any] | None = None,
    ) -> T:
        try:
            async with self._slots:
                async with asyncio.timeout(self.settings.health_timeout_seconds):
                    response = await self.client.request(
                        method, f"{origin.rstrip('/')}{path}", json=payload
                    )
            if response.status_code in (404, 409, 422):
                messages = {
                    404: "Synthetic record not found in the simulator.",
                    409: "Request ID already belongs to a different synthetic message.",
                    422: "Simulator rejected the request.",
                }
                raise DependencyFailure(response.status_code, messages[response.status_code])
            response.raise_for_status()
            return schema.model_validate(response.json())
        except (httpx.TimeoutException, TimeoutError) as error:
            raise DependencyFailure(
                504, "Simulator timed out. No successful result is available."
            ) from error
        except httpx.HTTPError as error:
            raise DependencyFailure(
                503, "Simulator is unavailable. Try again when it is healthy."
            ) from error
        except (ValidationError, ValueError) as error:
            raise DependencyFailure(502, "Simulator returned an invalid response.") from error

    async def patient(self, patient_id: str) -> PatientRecord:
        patient = await self.request(
            "GET", self.settings.ehr_service_url, f"/patients/{patient_id}", PatientRecord
        )
        if patient.patient_id != patient_id:
            raise DependencyFailure(502, "EHR returned a different patient.")
        return patient

    async def patient_context(self, patient_id: str) -> PatientContext:
        try:
            return PatientContext(status="available", patient=await self.patient(patient_id))
        except DependencyFailure as error:
            return PatientContext(
                status="not_found" if error.status_code == 404 else "unavailable",
                detail=error.detail,
            )

    async def documents(self, patient_id: str) -> DocumentContext:
        try:
            result = await self.request(
                "GET",
                self.settings.document_service_url,
                f"/patients/{patient_id}/documents",
                DocumentList,
            )
            if result.patient_id != patient_id or any(
                item.patient_id != patient_id for item in result.documents
            ):
                raise DependencyFailure(502, "Document simulator returned a different patient.")
            return DocumentContext(status="available", documents=result.documents)
        except DependencyFailure as error:
            return DocumentContext(
                status="not_found" if error.status_code == 404 else "unavailable",
                detail=error.detail,
            )

    async def eligibility(self, patient_id: str) -> EligibilityResponse:
        result = await self.request(
            "POST",
            self.settings.payer_service_url,
            "/eligibility/check",
            EligibilityResponse,
            {"patient_id": patient_id},
        )
        if result.patient_id != patient_id:
            raise DependencyFailure(502, "Payer returned a different patient.")
        return result

    async def record_message(self, request: MessageRequest) -> MessageRecord:
        result = await self.request(
            "POST",
            self.settings.communications_service_url,
            "/messages",
            MessageRecord,
            request.model_dump(mode="json"),
        )
        if any(getattr(result, key) != value for key, value in request.model_dump().items()):
            raise DependencyFailure(502, "Communications returned a mismatched receipt.")
        return result

    async def message(self, message_id: str) -> MessageRecord:
        result = await self.request(
            "GET",
            self.settings.communications_service_url,
            f"/messages/{message_id}",
            MessageRecord,
        )
        if str(result.message_id) != message_id:
            raise DependencyFailure(502, "Communications returned a different receipt.")
        return result
