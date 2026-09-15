from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from ai_gateway.provider import AISettings
from fastapi.testclient import TestClient
from orchestrator.config import Settings
from orchestrator.main import create_app

from scripts.manage_data import load_fixture

FIXTURE = load_fixture()
CASE = FIXTURE.cases[0]


@pytest.mark.parametrize(
    "failure, expected",
    [
        ("unavailable", 503),
        ("timeout", 504),
        ("malformed", 502),
        ("missing", 404),
    ],
)
def test_create_validates_ehr_before_persisting(failure: str, expected: int) -> None:
    def response(request: httpx.Request) -> httpx.Response:
        if failure == "timeout":
            raise httpx.ConnectTimeout("test", request=request)
        if failure == "unavailable":
            return httpx.Response(503)
        if failure == "missing":
            return httpx.Response(404)
        return httpx.Response(200, json={"unexpected": "body"})

    app = create_app(
        Settings(), AISettings(provider="mock"), http_transport=httpx.MockTransport(response)
    )
    app.state.case_repository = AsyncMock()
    with TestClient(app) as client:
        result = client.post("/cases", json={"patient_id": "syn-patient-001"})
        assert result.status_code == expected
        app.state.case_repository.create.assert_not_awaited()


@pytest.mark.parametrize("document_status, expected", [(404, "not_found"), (503, "unavailable")])
def test_partial_context_preserves_patient_and_document_failure(
    document_status: int,
    expected: str,
) -> None:
    def response(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/documents"):
            return httpx.Response(document_status)
        return httpx.Response(200, json=FIXTURE.patients[0].model_dump(mode="json"))

    app = create_app(
        Settings(), AISettings(provider="mock"), http_transport=httpx.MockTransport(response)
    )
    app.state.case_repository = AsyncMock()
    app.state.case_repository.get.return_value = CASE
    with TestClient(app) as client:
        context = client.get(f"/cases/{CASE.case_id}/context").json()
        assert context["patient"]["status"] == "available"
        assert context["documents"]["status"] == expected
        assert context["documents"]["documents"] is None


def test_message_timeout_is_not_retried() -> None:
    requests: list[httpx.Request] = []

    def response(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        raise httpx.ReadTimeout("test", request=request)

    app = create_app(
        Settings(), AISettings(provider="mock"), http_transport=httpx.MockTransport(response)
    )
    app.state.case_repository = AsyncMock()
    app.state.case_repository.get.return_value = CASE
    with TestClient(app) as client:
        result = client.post(
            f"/cases/{CASE.case_id}/messages",
            json={
                "request_id": str(uuid4()),
                "recipient_id": "syn-provider-001",
                "body": "Synthetic test",
            },
        )
        assert result.status_code == 504
        assert len(requests) == 1


def test_mismatched_patient_response_is_rejected() -> None:
    def response(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=FIXTURE.patients[1].model_dump(mode="json"))

    app = create_app(
        Settings(), AISettings(provider="mock"), http_transport=httpx.MockTransport(response)
    )
    app.state.case_repository = AsyncMock()
    with TestClient(app) as client:
        assert client.post("/cases", json={"patient_id": "syn-patient-001"}).status_code == 502
        app.state.case_repository.create.assert_not_awaited()
