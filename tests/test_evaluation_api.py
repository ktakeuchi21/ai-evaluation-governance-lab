import asyncio
import json
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from ai_gateway.foundry import FoundryError
from ai_gateway.provider import MockProvider
from fastapi.testclient import TestClient
from pydantic import BaseModel

from evaluation.api import create_app
from evaluation.case_prep import ROOT
from evaluation.storage import PRICE_PROFILE

BUNDLED = ROOT / "evaluation/recorded"
BASELINE = "20261010T035458Z-37eead9b80a8"
LOCAL_HEADERS = {"Origin": "http://127.0.0.1:8005", "X-Evaluation-Local": "1"}
REVIEW = {
    "usefulness": "needs_edit",
    "claim_support": "supported",
    "concise": False,
    "note": "Remove quotations repeated in the summary.",
    "review_seconds": 12.5,
}


@pytest.fixture
def local_client(tmp_path: Path) -> Iterator[TestClient]:
    app = create_app(
        database_path=tmp_path / "eval.sqlite3",
        recorded_roots=(BUNDLED,),
        provider_factory=lambda _: pytest.fail("Recorded reads must not create a provider"),
    )
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 45000)) as client:
        yield client


def request_body(**changes: object) -> dict[str, object]:
    return {
        "request_id": str(uuid4()),
        "dataset_version": "case-prep-v1",
        "variant": "baseline",
        "limit": 1,
        "max_output_tokens": 4096,
        "acknowledge_cost": True,
    } | changes


def setup_live(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_PROVIDER", "azure_foundry")
    monkeypatch.setenv("AI_MODEL", "case-prep-mini")
    monkeypatch.setenv(
        "AZURE_FOUNDRY_PROJECT_ENDPOINT",
        "https://lab-demo.services.ai.azure.com/api/projects/case-prep",
    )


def wait_for(client: TestClient, job_id: str, states: set[str]) -> dict[str, Any]:
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        job: dict[str, Any] = client.get(f"/jobs/{job_id}").json()
        if job["state"] in states:
            return job
        time.sleep(0.01)
    pytest.fail("Local mocked evaluation did not reach the expected state.")


def test_recorded_startup_and_reads_do_not_create_a_provider(local_client: TestClient) -> None:
    rows = local_client.get("/runs").json()["runs"]
    assert len(rows) == 4
    assert all(row["source"] == "recorded" and row["status"] == "completed" for row in rows)
    assert all(row["review_count"] == 0 for row in rows)
    assert sorted(row["attempted_count"] for row in rows) == [12, 12, 24, 24]
    baseline = next(row for row in rows if row["run_id"] == BASELINE)
    assert baseline["estimated_cost_usd"] == pytest.approx(0.09669825)
    holdout = next(row for row in rows if row["run_id"] == "20261010T043212Z-5a8e5d66a57c")
    assert holdout["estimated_cost_usd"] == pytest.approx(0.05632475)
    holdout_detail = local_client.get(f"/runs/{holdout['run_id']}").json()
    assert holdout_detail["dataset_match"] is True
    assert len(holdout_detail["snapshot_cases"]) == 12
    failed_case = next(
        case for case in holdout_detail["report"]["results"] if case["case_id"] == "case-prep-31"
    )
    assert failed_case["checks"]["flags_exact"] is False
    assert failed_case["checks"]["next_step_exact"] is False
    configuration = local_client.get("/config").json()
    assert configuration["provider"]["ready_to_attempt"] is False
    assert configuration["active_job"] is None
    detail = local_client.get(f"/runs/{BASELINE}").json()
    assert detail["dataset_match"] is True
    assert len(detail["snapshot_cases"]) == 24
    assert detail["snapshot_cases"][0]["expected"]
    assert detail["report"]["estimated_cost_usd"] is None
    case = local_client.get(f"/runs/{BASELINE}/cases/case-prep-01").json()
    assert case["input"]["synthetic"] is True
    assert case["result"]["case_id"] == "case-prep-01"
    assert case["review"] is None
    assert case["evidence_sources"]


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": "http://127.0.0.1:8005"},
        {"X-Evaluation-Local": "1"},
        {"Origin": "https://evil.test", "X-Evaluation-Local": "1"},
        {"Origin": "http://127.0.0.1:8005", "X-Evaluation-Local": "0"},
        {"Origin": "http://evil.test", "X-Evaluation-Local": "1", "Host": "evil.test"},
    ],
)
def test_review_writes_require_local_origin_and_header(
    local_client: TestClient, headers: dict[str, str]
) -> None:
    response = local_client.put(
        f"/runs/{BASELINE}/cases/case-prep-01/review", json=REVIEW, headers=headers
    )
    assert response.status_code == 403


def test_rejects_invalid_host_remote_peers_and_cross_origin_reads(tmp_path: Path) -> None:
    app = create_app(database_path=tmp_path / "eval.sqlite3", recorded_roots=())
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("203.0.113.1", 5000)) as client:
        assert client.get("/health").status_code == 403
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)) as client:
        assert client.get("/health", headers={"Host": "evil.test:8005"}).status_code == 403
        assert client.get("/health", headers={"Origin": "https://evil.test"}).status_code == 403


def test_body_limits_and_write_validation(local_client: TestClient) -> None:
    path = f"/runs/{BASELINE}/cases/case-prep-01/review"
    assert (
        local_client.put(
            path, json=REVIEW | {"note": "x" * 4001}, headers=LOCAL_HEADERS
        ).status_code
        == 422
    )
    assert (
        local_client.put(
            path, json=REVIEW | {"note": "x" * 33000}, headers=LOCAL_HEADERS
        ).status_code
        == 413
    )
    assert (
        local_client.put(
            path, json=REVIEW | {"usefulness": "approved"}, headers=LOCAL_HEADERS
        ).status_code
        == 422
    )
    assert (
        local_client.put(
            path, json=REVIEW | {"review_seconds": -1}, headers=LOCAL_HEADERS
        ).status_code
        == 422
    )
    assert local_client.put(path, content="{}", headers=LOCAL_HEADERS).status_code == 415
    response = local_client.put(
        path, json=REVIEW | {"secret-field": "do-not-echo"}, headers=LOCAL_HEADERS
    )
    assert response.status_code == 422
    assert "do-not-echo" not in response.text


def test_review_survives_restart_and_remains_separate_from_report(tmp_path: Path) -> None:
    database = tmp_path / "eval.sqlite3"
    for iteration in range(2):
        app = create_app(database_path=database, recorded_roots=(BUNDLED,))
        with TestClient(
            app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)
        ) as client:
            path = f"/runs/{BASELINE}/cases/case-prep-01/review"
            if iteration == 0:
                saved = client.put(path, json=REVIEW, headers=LOCAL_HEADERS)
                assert saved.status_code == 200
                assert saved.json()["timing_method"] == "browser_stopwatch_unverified"
                assert saved.json()["revision"] == 1
            else:
                case = client.get(f"/runs/{BASELINE}/cases/case-prep-01").json()
                assert case["review"]["note"] == REVIEW["note"]
                assert case["result"]["summary_factual_accuracy"] == "unassessed"
                saved = client.put(
                    path, json=REVIEW | {"review_seconds": None}, headers=LOCAL_HEADERS
                )
                assert saved.json()["revision"] == 2
                assert saved.json()["timing_method"] == "not_recorded"
            assert client.get(f"/runs/{BASELINE}").json()["run"]["review_count"] == 1
            assert (
                client.put(
                    f"/runs/{BASELINE}/cases/case-prep-99/review",
                    json=REVIEW,
                    headers=LOCAL_HEADERS,
                ).status_code
                == 404
            )


class BlockingProvider(MockProvider):
    calls = 0

    async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        self.calls += 1
        await asyncio.Event().wait()
        return await super().generate_structured(prompt, schema)


def test_live_job_idempotency_singleton_and_cancellation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_live(monkeypatch)
    provider = BlockingProvider()
    app = create_app(
        database_path=tmp_path / "eval.sqlite3",
        recorded_roots=(),
        live_enabled=True,
        price_profile=PRICE_PROFILE,
        provider_factory=lambda _: provider,
    )
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)) as client:
        assert provider.calls == 0
        body = request_body(limit=2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(
                pool.map(lambda _: client.post("/jobs", json=body, headers=LOCAL_HEADERS), range(2))
            )
        assert all(reply.status_code == 202 for reply in replies)
        job = replies[0].json()
        assert replies[1].json()["job_id"] == job["job_id"]
        wait_for(client, job["job_id"], {"running"})
        repeated = client.post("/jobs", json=body, headers=LOCAL_HEADERS)
        assert repeated.status_code == 202
        assert repeated.json()["job_id"] == job["job_id"]
        assert (
            client.post("/jobs", json=body | {"limit": 3}, headers=LOCAL_HEADERS).status_code == 409
        )
        assert client.post("/jobs", json=request_body(), headers=LOCAL_HEADERS).status_code == 409
        cancelled = client.post(f"/jobs/{job['job_id']}/cancel", json={}, headers=LOCAL_HEADERS)
        assert cancelled.json()["state"] == "cancelled"
        assert cancelled.json()["started_cases"] == 1
        assert cancelled.json()["completed_cases"] == 0
        assert provider.calls == 1
        assert client.get("/config").json()["active_job"] is None
        assert client.post("/jobs", json=body, headers=LOCAL_HEADERS).json()["state"] == "cancelled"


def test_live_requests_require_enablement_profile_and_bounds(
    local_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert local_client.post("/jobs", json=request_body(), headers=LOCAL_HEADERS).status_code == 409
    setup_live(monkeypatch)
    app = create_app(
        database_path=tmp_path / "limits.sqlite3",
        recorded_roots=(),
        live_enabled=True,
        price_profile=PRICE_PROFILE,
        provider_factory=lambda _: pytest.fail("Invalid input must not instantiate a provider"),
    )
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)) as client:
        for fields in (
            {"limit": 25},
            {"limit": 0},
            {"max_output_tokens": 4097},
            {"acknowledge_cost": False},
            {"dataset_version": "../../secret"},
            {"request_id": "bad"},
            {"variant": "unknown"},
        ):
            assert (
                client.post("/jobs", json=request_body(**fields), headers=LOCAL_HEADERS).status_code
                == 422
            )


def test_partial_results_survive_interruption_without_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_live(monkeypatch)
    from scripts.foundry_demo import RunReport

    saved_report = RunReport.model_validate_json((BUNDLED / f"{BASELINE}.json").read_bytes())
    output = saved_report.results[0].output
    assert output is not None

    class OneThenWait(MockProvider):
        calls = 0

        async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
            self.calls += 1
            if self.calls > 1:
                await asyncio.Event().wait()
            return await super().generate_structured(prompt, schema)

    provider = OneThenWait(structured_fixture=output.model_dump())
    database = tmp_path / "eval.sqlite3"
    app = create_app(
        database_path=database,
        recorded_roots=(),
        live_enabled=True,
        price_profile=PRICE_PROFILE,
        provider_factory=lambda _: provider,
    )
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)) as client:
        job = client.post("/jobs", json=request_body(limit=2), headers=LOCAL_HEADERS).json()
        wait_for(client, job["job_id"], {"running"})
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            progress = client.get(f"/jobs/{job['job_id']}").json()
            if progress["completed_cases"] == 1:
                break
            time.sleep(0.01)
        assert progress["completed_cases"] == 1
        assert progress["started_cases"] == 2
        assert progress["current_case_id"] == "case-prep-02"
    assert provider.calls == 2
    restarted = create_app(
        database_path=database,
        recorded_roots=(),
        live_enabled=True,
        price_profile=PRICE_PROFILE,
        provider_factory=lambda _: pytest.fail("Interrupted requests must not replay"),
    )
    with TestClient(
        restarted, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)
    ) as client:
        progress = client.get(f"/jobs/{job['job_id']}").json()
        assert progress["state"] == "interrupted"
        assert progress["completed_cases"] == 1
        run = client.get(f"/runs/{job['run_id']}").json()
        assert run["run"]["source"] == "live"
        assert len(run["report"]["results"]) == 1
        assert run["report"]["dataset_sha256"] == saved_report.dataset_sha256


def test_infrastructure_failure_stops_without_retry_and_withholds_raw_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_live(monkeypatch)

    class FailedProvider(MockProvider):
        calls = 0

        async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
            self.calls += 1
            raise FoundryError("permission", "Check the configured Azure role.")

    provider = FailedProvider()
    app = create_app(
        database_path=tmp_path / "eval.sqlite3",
        recorded_roots=(),
        live_enabled=True,
        price_profile=PRICE_PROFILE,
        provider_factory=lambda _: provider,
    )
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)) as client:
        job = client.post("/jobs", json=request_body(limit=3), headers=LOCAL_HEADERS).json()
        result = wait_for(client, job["job_id"], {"failed"})
        assert result["completed_cases"] == 1
        assert provider.calls == 1
        assert client.get(f"/runs/{job['run_id']}").json()["run"]["estimated_cost_usd"] is None


def test_second_service_cannot_take_over_active_database(tmp_path: Path) -> None:
    database = tmp_path / "eval.sqlite3"
    first = create_app(database_path=database, recorded_roots=())
    second = create_app(database_path=database, recorded_roots=())
    with TestClient(first, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)) as client:
        with pytest.raises(RuntimeError, match="already running"), TestClient(second):
            pass
        assert client.get("/health").status_code == 200


def test_import_rejects_changed_provenance_checks_and_summary(tmp_path: Path) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    original = json.loads((BUNDLED / f"{BASELINE}.json").read_text())
    changed = json.loads(json.dumps(original))
    changed["dataset_sha256"] = "0" * 64
    (reports / "changed-dataset.json").write_text(json.dumps(changed))
    changed = json.loads(json.dumps(original))
    changed["results"][0]["checks"]["missing_documents_exact"] = False
    (reports / "changed-checks.json").write_text(json.dumps(changed))
    changed = json.loads(json.dumps(original))
    changed["summary"]["cases_passing_all_automatic_checks"] = 999
    (reports / "changed-summary.json").write_text(json.dumps(changed))
    original["results"][0]["prompt"] += " Additional hidden instruction."
    (reports / "changed-prompt.json").write_text(json.dumps(original))
    app = create_app(database_path=tmp_path / "eval.sqlite3", recorded_roots=(reports,))
    with TestClient(app, base_url="http://127.0.0.1:8005", client=("127.0.0.1", 5000)) as client:
        assert client.get("/runs").json() == {"runs": []}
