"""All writes occur in the isolated stack fixture's disposable database."""

import asyncio
from uuid import uuid4

import httpx
import pytest

from scripts.manage_data import seed
from scripts.test_stack import LiveStack

pytestmark = pytest.mark.integration
CASE_ID = "10000000-0000-4000-8000-000000000001"


def test_live_stack_health_and_database(stack: LiveStack) -> None:
    with httpx.Client(base_url=stack.origin, timeout=15) as client:
        assert client.get("/health").json()["status"] == "ok"
        status = client.get("/system/status").json()
        assert status["status"] == "healthy"
        assert len(status["services"]) == 5
        assert all(item["status"] == "healthy" for item in status["services"].values())
        assert status["database"]["status"] == "healthy"
        assert status["ai_provider"]["status"] == "mock"


def test_real_http_smoke_path_and_message_idempotency(stack: LiveStack) -> None:
    with httpx.Client(base_url=stack.origin, timeout=15) as client:
        case = client.get(f"/cases/{CASE_ID}").json()
        assert case["patient_id"] == "syn-patient-001"
        context = client.get(f"/cases/{CASE_ID}/context").json()
        assert context["patient"]["patient"]["last_name"] == "Alpha"
        assert len(context["documents"]["documents"]) == 2
        eligibility = client.post(f"/cases/{CASE_ID}/eligibility").json()
        assert eligibility["eligibility"] == "eligible"
        assert client.get(f"/cases/{CASE_ID}").json() == case
        body = {
            "request_id": str(uuid4()),
            "recipient_id": "syn-provider-001",
            "body": "Synthetic integration message",
        }
        response = client.post(f"/cases/{CASE_ID}/messages", json=body)
        assert response.status_code == 202
        receipt = response.json()
        assert receipt["case_id"] == CASE_ID
        assert receipt["delivered"] is False
        assert receipt["body"] == body["body"]
        assert client.post(f"/cases/{CASE_ID}/messages", json=body).json() == receipt
        assert (
            client.post(
                f"/cases/{CASE_ID}/messages", json={**body, "body": "Changed synthetic content"}
            ).status_code
            == 409
        )
        assert client.get(f"/cases/{CASE_ID}/messages/{receipt['message_id']}").json() == receipt
        assert client.get(f"/cases/{CASE_ID}").json() == case
        other_case = "10000000-0000-4000-8000-000000000002"
        assert (
            client.get(f"/cases/{other_case}/messages/{receipt['message_id']}").status_code == 404
        )


def test_unknown_ids_empty_documents_and_eligibility_fixtures(stack: LiveStack) -> None:
    assert httpx.get(stack.url("ehr-simulator") + "/patients/syn-missing").status_code == 404
    docs = stack.url("document-simulator")
    assert httpx.get(docs + "/patients/syn-patient-002/documents").json()["documents"] == []
    assert httpx.get(docs + "/patients/syn-missing/documents").status_code == 404
    payer = stack.url("payer-simulator")
    for patient, expected in [
        ("syn-patient-001", "eligible"),
        ("syn-patient-003", "ineligible"),
        ("syn-patient-004", "unknown"),
        ("syn-patient-005", "unknown"),
        ("syn-missing", "unknown"),
    ]:
        result = httpx.post(payer + "/eligibility/check", json={"patient_id": patient}).json()
        assert result["eligibility"] == expected
        assert result["synthetic"] is True
        if patient in {"syn-patient-005", "syn-missing"}:
            assert result["fixture_version"] is None
    with httpx.Client(base_url=stack.origin) as client:
        assert client.get(f"/cases/{uuid4()}").status_code == 404
        assert client.post("/cases", json={"patient_id": "syn-missing"}).status_code == 404
        assert client.post("/cases", json={"patient_id": "real-patient"}).status_code == 422
        assert client.get("/cases?limit=51").status_code == 422
        assert client.get("/cases?offset=-1").status_code == 422
        page = client.get("/cases?limit=2&offset=2").json()
        assert len(page["items"]) == 2 and page["offset"] == 2
        assert page["items"][0]["case"]["patient_id"] == "syn-patient-003"


def test_persistence_across_all_api_restarts(stack: LiveStack) -> None:
    case_response = httpx.post(stack.origin + "/cases", json={"patient_id": "syn-patient-006"})
    assert case_response.status_code == 201
    case = case_response.json()
    assert case["status"] == "draft"
    body = {
        "request_id": str(uuid4()),
        "recipient_id": "syn-provider-001",
        "body": "Synthetic persistence check",
    }
    receipt = httpx.post(stack.origin + f"/cases/{case['case_id']}/messages", json=body).json()
    seed(stack.database.dsn)  # Re-seeding must preserve both developer-created records.
    stack.restart()
    assert httpx.get(stack.origin + f"/cases/{case['case_id']}").json() == case
    assert (
        httpx.get(
            stack.origin + f"/cases/{case['case_id']}/messages/{receipt['message_id']}"
        ).json()
        == receipt
    )
    assert (
        httpx.post(stack.origin + f"/cases/{CASE_ID}/eligibility").json()["eligibility"]
        == "eligible"
    )


def test_get_requests_cannot_record_messages(stack: LiveStack) -> None:
    assert httpx.get(stack.origin + f"/cases/{CASE_ID}/messages").status_code == 405
    assert httpx.get(stack.url("communications-simulator") + "/messages").status_code == 405
    response = httpx.post(
        stack.url("communications-simulator") + "/messages",
        json={
            "request_id": str(uuid4()),
            "recipient_id": "syn-provider-001",
            "body": "Synthetic test",
            "channel": "email",
        },
    )
    assert response.status_code == 422


async def test_concurrent_message_retries_return_one_persisted_receipt(stack: LiveStack) -> None:
    body = {
        "request_id": str(uuid4()),
        "recipient_id": "syn-provider-001",
        "body": "Concurrent synthetic retries",
    }
    async with httpx.AsyncClient(base_url=stack.origin, timeout=15) as client:
        replies = await asyncio.gather(
            *(client.post(f"/cases/{CASE_ID}/messages", json=body) for _ in range(4))
        )
        assert all(reply.status_code == 202 for reply in replies)
        receipt = replies[0].json()
        assert all(reply.json() == receipt for reply in replies)
        stored = await client.get(f"/cases/{CASE_ID}/messages/{receipt['message_id']}")
        assert stored.json() == receipt
