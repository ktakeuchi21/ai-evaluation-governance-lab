from unittest.mock import AsyncMock
from uuid import uuid4

import psycopg
import pytest
from communications_simulator.main import create_app as communications_app
from document_simulator.main import create_app as document_app
from ehr_simulator.main import create_app as ehr_app
from fastapi import FastAPI
from fastapi.testclient import TestClient
from orchestrator.main import create_app as orchestrator_app
from payer_simulator.main import create_app as payer_app
from shared_models.workspace import DocumentList

from scripts.manage_data import load_fixture


@pytest.mark.parametrize(
    ("app", "name"),
    [
        (orchestrator_app(), "orchestrator"),
        (payer_app(), "payer-simulator"),
        (ehr_app(), "ehr-simulator"),
        (document_app(), "document-simulator"),
        (communications_app(), "communications-simulator"),
    ],
)
def test_lifespan_and_health(app: FastAPI, name: str) -> None:
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": name, "synthetic_only": True}
        assert client.get("/openapi.json").status_code == 200


def test_ehr_returns_repository_record_and_404() -> None:
    app = ehr_app()
    fixture = load_fixture().patients[0]
    app.state.repository = AsyncMock()
    app.state.repository.get.return_value = fixture
    with TestClient(app) as client:
        assert client.get(f"/patients/{fixture.patient_id}").json() == fixture.model_dump(
            mode="json"
        )
        app.state.repository.get.return_value = None
        assert client.get("/patients/syn-missing").status_code == 404
        assert client.get("/patients/not-synthetic").status_code == 422


def test_document_empty_is_distinct_from_unknown() -> None:
    app = document_app()
    app.state.repository = AsyncMock()
    app.state.repository.get.return_value = DocumentList(patient_id="syn-patient-002", documents=[])
    with TestClient(app) as client:
        assert client.get("/patients/syn-patient-002/documents").json()["documents"] == []
        app.state.repository.get.return_value = None
        assert client.get("/patients/syn-missing/documents").status_code == 404


def test_database_error_is_redacted_and_does_not_break_liveness() -> None:
    app = ehr_app()
    app.state.repository = AsyncMock()
    app.state.repository.get.side_effect = psycopg.OperationalError("do-not-expose-secret")
    with TestClient(app) as client:
        result = client.get("/patients/syn-patient-001")
        assert result.status_code == 503
        assert "do-not-expose-secret" not in result.text
        assert client.get("/health").status_code == 200


def test_message_contract_rejects_real_channels_and_unbounded_bodies() -> None:
    app = communications_app()
    app.state.repository = AsyncMock()
    body = {"request_id": str(uuid4()), "recipient_id": "syn-provider-001", "body": "Demo"}
    with TestClient(app) as client:
        assert client.post("/messages", json={**body, "channel": "email"}).status_code == 422
        assert client.post("/messages", json={**body, "body": "x" * 2001}).status_code == 422
        assert (
            client.post("/messages", json={**body, "recipient_id": "real@example.com"}).status_code
            == 422
        )
        app.state.repository.record.assert_not_awaited()
