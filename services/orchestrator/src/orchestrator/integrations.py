"""Future execution-event export boundary; deliberately has no remote adapter yet."""

from typing import Protocol

from pydantic import JsonValue
from shared_models.domain import ComponentStatus

from orchestrator.config import Settings


class ExecutionEventSink(Protocol):
    async def emit(self, event: dict[str, JsonValue]) -> None: ...


class DisabledEventSink:
    async def emit(self, event: dict[str, JsonValue]) -> None:
        """Local default: no event storage, network calls, or evaluation execution."""


def integration_status(settings: Settings) -> tuple[ComponentStatus, ComponentStatus]:
    databricks_configured = bool(
        settings.databricks_host or settings.databricks_token.get_secret_value()
    )
    databricks = ComponentStatus(
        status="configured_not_connected" if databricks_configured else "disabled",
        detail="Configuration present; adapter deferred. No connection attempted."
        if databricks_configured
        else "Optional. No Databricks credentials required.",
    )
    mlflow = ComponentStatus(
        status="configured_not_connected" if settings.mlflow_tracking_uri else "disabled",
        detail="Tracking URI present; adapter deferred. No connection attempted."
        if settings.mlflow_tracking_uri
        else "Optional. Tracking adapter is deferred.",
    )
    return databricks, mlflow
