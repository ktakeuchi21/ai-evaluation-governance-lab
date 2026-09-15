"""Milestone 2 HTTP value contracts; no persistence implementation."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from shared_models.domain import Case, Contract, SyntheticId, SyntheticPatient

FixtureVersion = Annotated[str, Field(min_length=1, max_length=40)]


class PatientRecord(SyntheticPatient):
    fixture_version: FixtureVersion | None = None


class CaseRecord(Case):
    synthetic: Literal[True] = True
    fixture_version: FixtureVersion | None = None


class CreateCase(Contract):
    patient_id: SyntheticId


class DocumentPatient(Contract):
    patient_id: SyntheticId
    synthetic: Literal[True] = True
    fixture_version: FixtureVersion | None = None


class SyntheticDocument(Contract):
    document_id: SyntheticId
    patient_id: SyntheticId
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(max_length=2000)
    status: Literal["available"] = "available"
    synthetic: Literal[True] = True
    fixture_version: FixtureVersion | None = None


class DocumentList(Contract):
    patient_id: SyntheticId
    synthetic: Literal[True] = True
    documents: list[SyntheticDocument]


class EligibilityRequest(Contract):
    patient_id: SyntheticId


class EligibilityResponse(Contract):
    patient_id: SyntheticId
    eligibility: Literal["eligible", "ineligible", "unknown"]
    message: str = Field(min_length=1, max_length=500)
    synthetic: Literal[True] = True
    fixture_version: FixtureVersion | None = None


class MessageRequest(Contract):
    request_id: UUID
    case_id: UUID | None = None
    recipient_id: SyntheticId
    channel: Literal["synthetic"] = "synthetic"
    body: str = Field(min_length=1, max_length=2000)


class CaseMessageRequest(Contract):
    request_id: UUID
    recipient_id: SyntheticId
    body: str = Field(min_length=1, max_length=2000)


class MessageRecord(MessageRequest):
    message_id: UUID
    created_at: AwareDatetime
    status: Literal["recorded"] = "recorded"
    delivered: Literal[False] = False
    synthetic: Literal[True] = True
    fixture_version: FixtureVersion | None = None


class PatientContext(Contract):
    status: Literal["available", "not_found", "unavailable"]
    patient: PatientRecord | None = None
    detail: str | None = None


class DocumentContext(Contract):
    status: Literal["available", "not_found", "unavailable"]
    documents: list[SyntheticDocument] | None = None
    detail: str | None = None


class CaseSummary(Contract):
    case: CaseRecord
    patient: PatientContext


class CasePage(Contract):
    items: list[CaseSummary]
    total: int
    limit: int
    offset: int


class CaseDetail(CaseSummary):
    documents: DocumentContext
