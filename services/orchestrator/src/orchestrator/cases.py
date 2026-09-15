import asyncio
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from shared_models.workspace import (
    CaseDetail,
    CaseMessageRequest,
    CasePage,
    CaseRecord,
    CaseSummary,
    CreateCase,
    EligibilityResponse,
    MessageRecord,
    MessageRequest,
)

from orchestrator.repository import CaseRepository
from orchestrator.simulators import Simulators

router = APIRouter(prefix="/cases", tags=["Synthetic cases"])


def repository(request: Request) -> CaseRepository:
    return cast(CaseRepository, request.app.state.case_repository)


def simulators(request: Request) -> Simulators:
    return cast(Simulators, request.app.state.simulators)


async def require_case(request: Request, case_id: UUID) -> CaseRecord:
    case = await repository(request).get(case_id)
    if case is None:
        raise HTTPException(404, "Synthetic case not found.")
    return case


@router.get("", response_model=CasePage)
async def list_cases(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
) -> CasePage:
    cases, total = await repository(request).list(limit, offset)
    patients = await asyncio.gather(
        *(simulators(request).patient_context(case.patient_id) for case in cases)
    )
    return CasePage(
        items=[
            CaseSummary(case=case, patient=patient)
            for case, patient in zip(cases, patients, strict=True)
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=CaseRecord, status_code=201)
async def create_case(request: Request, body: CreateCase) -> CaseRecord:
    await simulators(request).patient(body.patient_id)
    return await repository(request).create(body.patient_id)


@router.get("/{case_id}", response_model=CaseRecord)
async def get_case(request: Request, case_id: UUID) -> CaseRecord:
    return await require_case(request, case_id)


@router.get("/{case_id}/context", response_model=CaseDetail)
async def case_context(request: Request, case_id: UUID) -> CaseDetail:
    case = await require_case(request, case_id)
    patient, documents = await asyncio.gather(
        simulators(request).patient_context(case.patient_id),
        simulators(request).documents(case.patient_id),
    )
    return CaseDetail(case=case, patient=patient, documents=documents)


@router.post("/{case_id}/eligibility", response_model=EligibilityResponse)
async def check_eligibility(request: Request, case_id: UUID) -> EligibilityResponse:
    case = await require_case(request, case_id)
    return await simulators(request).eligibility(case.patient_id)


@router.post("/{case_id}/messages", response_model=MessageRecord, status_code=202)
async def record_message(
    request: Request, case_id: UUID, body: CaseMessageRequest
) -> MessageRecord:
    await require_case(request, case_id)
    message = MessageRequest(case_id=case_id, **body.model_dump())
    return await simulators(request).record_message(message)


@router.get("/{case_id}/messages/{message_id}", response_model=MessageRecord)
async def get_message(request: Request, case_id: UUID, message_id: UUID) -> MessageRecord:
    await require_case(request, case_id)
    result = await simulators(request).message(str(message_id))
    if result.case_id != case_id:
        raise HTTPException(404, "Synthetic message not found for this case.")
    return result
