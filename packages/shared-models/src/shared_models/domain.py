"""Small shared contracts, not database entities or workflow implementations."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, JsonValue, StringConstraints

SyntheticId = Annotated[str, StringConstraints(pattern=r"^syn-[a-z0-9][a-z0-9-]{0,63}$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SyntheticPatient(Contract):
    patient_id: SyntheticId
    first_name: str
    last_name: str
    date_of_birth: date
    synthetic: Literal[True] = True


class Case(Contract):
    case_id: UUID
    patient_id: SyntheticId
    status: Literal["draft", "ready", "in_progress", "awaiting_human", "completed", "failed"]
    created_at: AwareDatetime
    updated_at: AwareDatetime


class AgentRun(Contract):
    run_id: UUID
    case_id: UUID
    agent_version: str
    model_provider: str
    model_name: str
    started_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    status: Literal["pending", "running", "awaiting_human", "completed", "failed", "cancelled"]


class ToolCall(Contract):
    tool_call_id: UUID
    run_id: UUID
    tool_name: str
    arguments: dict[str, JsonValue]
    result: JsonValue = None
    started_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    success: bool | None = None


class EvaluationResult(Contract):
    evaluation_id: UUID
    run_id: UUID
    metric_name: str
    metric_value: float
    passed: bool | None = None


class HealthResponse(Contract):
    service: str
    status: Literal["ok"] = "ok"
    synthetic_only: Literal[True] = True


class ComponentStatus(Contract):
    status: Literal[
        "healthy", "unavailable", "disabled", "configured_not_connected", "mock", "not_implemented"
    ]
    detail: str


class SystemStatus(Contract):
    status: Literal["healthy", "degraded"]
    checked_at: datetime
    synthetic_only: Literal[True] = True
    services: dict[str, ComponentStatus]
    database: ComponentStatus
    ai_provider: ComponentStatus
    databricks: ComponentStatus
    mlflow: ComponentStatus
