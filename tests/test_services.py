import logging

import pytest
from communications_simulator.main import app as communications
from document_simulator.main import app as documents
from ehr_simulator.main import app as ehr
from fastapi import FastAPI
from fastapi.testclient import TestClient
from orchestrator.main import app as orchestrator
from payer_simulator.main import app as payer


@pytest.mark.parametrize(
    ("app", "name"),
    [
        (orchestrator, "orchestrator"),
        (payer, "payer-simulator"),
        (ehr, "ehr-simulator"),
        (documents, "document-simulator"),
        (communications, "communications-simulator"),
    ],
)
def test_lifespan_and_health(app: FastAPI, name: str) -> None:
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": name, "synthetic_only": True}
        assert client.get("/openapi.json").status_code == 200


def test_synthetic_contracts() -> None:
    with TestClient(payer) as client:
        response = client.post("/eligibility/check", json={"patient_id": "syn-patient-001"})
        assert response.status_code == 200
        assert response.json()["eligibility"] == "unknown"
    with TestClient(ehr) as client:
        response = client.get("/patients/syn-patient-001")
        assert response.status_code == 200
        assert response.json()["synthetic"] is True
        assert response.json()["first_name"] == "Synthetic"
        assert client.get("/patients/real-patient").status_code == 422
    with TestClient(documents) as client:
        response = client.get("/patients/syn-patient-001/documents")
        assert response.status_code == 200
        assert response.json()["documents"][0]["status"] == "placeholder"


def test_message_logged_never_delivered(caplog: pytest.LogCaptureFixture) -> None:
    with (
        TestClient(communications) as client,
        caplog.at_level(logging.INFO, logger="uvicorn.error"),
    ):
        response = client.post(
            "/messages", json={"recipient_id": "syn-provider-001", "body": "Synthetic fixture only"}
        )
        assert response.status_code == 202
        assert response.json()["status"] == "logged"
        assert response.json()["delivered"] is False
        assert "Synthetic fixture only" in caplog.text
        assert (
            client.post(
                "/messages",
                json={"recipient_id": "syn-provider-001", "body": "demo", "channel": "email"},
            ).status_code
            == 422
        )
