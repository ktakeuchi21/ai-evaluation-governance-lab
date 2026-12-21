import json
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from evaluation.case_prep import (
    DATASET_PATH,
    PROMPT_VERSION,
    Variant,
    build_prompt,
    digest,
    evidence_sources,
    load_dataset,
)
from scripts import foundry_native_eval as native
from scripts.export_foundry_eval import (
    SUMMARY_QUERY,
    ExportManifest,
    ExportRow,
    write_export,
)


def fixture_export(tmp_path: Path) -> tuple[Path, list[ExportRow]]:
    """Explicit saved-output unit fixtures; these are never presented as model-quality results."""
    dataset, fingerprint = load_dataset(DATASET_PATH)
    rows = []
    for example in dataset.examples[17:19]:
        for variant in ("baseline", "grounded"):
            selected_variant: Variant = "baseline" if variant == "baseline" else "grounded"
            prompt = build_prompt(example.input, selected_variant)
            summary = f"Saved {variant} unit-test summary for {example.case_id}."
            rows.append(
                ExportRow(
                    item_id=f"fixture-{example.case_id}-{variant}",
                    run_id=f"fixture-{variant}",
                    case_id=example.case_id,
                    variant=selected_variant,
                    query=SUMMARY_QUERY + f" Requested patient: {example.input.patient_id}.",
                    response=summary,
                    context=json.dumps(
                        {
                            "case": example.input.model_dump(mode="json"),
                            "evidence_sources": evidence_sources(example.input),
                        },
                        sort_keys=True,
                    ),
                    ground_truth="AUTHORED_EXPECTED_MUST_NOT_REACH_JUDGE",
                    ground_truth_kind="authored_structured_rubric_json",
                    original_prompt=prompt,
                    source_report_sha256="a" * 64,
                    dataset_version=dataset.version,
                    dataset_sha256=fingerprint,
                    prompt_version=PROMPT_VERSION,
                    prompt_sha256=digest(prompt),
                    response_sha256=digest(summary),
                )
            )
    manifest = ExportManifest(
        created_at="2026-10-10T00:00:00+00:00",
        attempted_cases=4,
        exported_cases=4,
        omitted_cases=[],
        source_reports=[],
        limitations=["Unit fixture only."],
    )
    path = tmp_path / "summaries.jsonl"
    write_export(path, rows, manifest)
    return path, rows


def fixture_state(tmp_path: Path) -> tuple[Path, native.NativeState]:
    data, _ = fixture_export(tmp_path)
    state = native.prepare(data, "case-prep-18", "case-prep-mini")
    path = tmp_path / "receipt.json"
    native.save_state(path, state, new=True)
    return path, state


class FakeGateway:
    def __init__(self, path: Path, fail: str | None = None):
        self.path = path
        self.fail = fail
        self.calls: list[str] = []

    def create_eval(self, state: native.NativeState) -> dict[str, Any]:
        self.calls.append("create_eval")
        saved = native.NativeState.model_validate_json(self.path.read_bytes())
        assert saved.stage == "eval_pending"
        assert saved.eval_id is None
        if self.fail == "eval":
            raise RuntimeError("Bearer SECRET-DO-NOT-LOG")
        return {"id": "eval_fixture"}

    def create_run(self, state: native.NativeState) -> dict[str, Any]:
        self.calls.append("create_run")
        saved = native.NativeState.model_validate_json(self.path.read_bytes())
        assert saved.stage == "run_pending"
        assert saved.eval_id == "eval_fixture"
        assert state.eval_id == saved.eval_id
        if self.fail == "run":
            raise RuntimeError("Bearer SECRET-DO-NOT-LOG")
        return {"id": "run_fixture", "report_url": "https://ai.azure.com/evaluations/fixture"}

    def read_run(self, state: native.NativeState) -> dict[str, Any]:
        self.calls.append("read_run")
        return {
            "eval_id": state.eval_id,
            "run_id": state.run_id,
            "operation_id": state.operation_id if self.fail != "wrong_operation" else "wrong",
            "status": "completed",
            "report_url": "https://ai.azure.com/evaluations/fixture",
            "result_counts": {"total": 2, "passed": 1, "failed": 0, "errored": 1},
            "actual_cost_usd": None,
        }


def test_prepare_is_offline_balanced_and_never_overwrites(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data, rows = fixture_export(tmp_path)

    def forbidden_client(*args: Any, **kwargs: Any) -> Any:
        pytest.fail("Offline preparation must not construct a cloud client.")

    monkeypatch.setattr(native, "azure_gateway", forbidden_client)
    destination = tmp_path / "receipt.json"
    args = ["prepare", "--data", str(data), "--state", str(destination)]
    assert native.main(args) == 0
    state = native.NativeState.model_validate_json(destination.read_bytes())
    assert state.selected_rows == rows[:2]
    assert state.stage == "prepared"
    assert state.cost_basis.conditional_model_cost_usd == 0.712
    assert state.cost_basis.verified_spend_cap_usd is None
    original = destination.read_bytes()
    assert native.main(args) == 1
    assert destination.read_bytes() == original
    assert "Saved baseline" not in capsys.readouterr().out


def test_prepare_rejects_tampered_manifest_and_missing_variant(tmp_path: Path) -> None:
    data, rows = fixture_export(tmp_path)
    data.write_text(data.read_text() + "\n")
    with pytest.raises(native.NativeError, match="hashes or counts"):
        native.prepare(data, "case-prep-18", "case-prep-mini")
    with pytest.raises(native.NativeError, match="one baseline"):
        native.validate_rows(rows[:1])
    with pytest.raises(native.NativeError, match="same case"):
        native.validate_rows([rows[0], rows[3]])


def test_actual_response_hash_and_source_snapshot_are_required(tmp_path: Path) -> None:
    _, rows = fixture_export(tmp_path)
    rows[0].response = "Changed response without updating provenance"
    with pytest.raises(native.NativeError, match="hashes"):
        native.validate_rows(rows[:2])


def test_expected_labels_and_full_prompt_are_not_cloud_evaluator_inputs(tmp_path: Path) -> None:
    _, state = fixture_state(tmp_path)
    for row in state.selected_rows:
        item = native.cloud_item(row)
        assert item["response"] == row.response
        assert item["context"] == row.context
        assert item["prompt_sha256"] == row.prompt_sha256
        assert "ground_truth" not in item
        assert "original_prompt" not in item
        assert "AUTHORED_EXPECTED_MUST_NOT_REACH_JUDGE" not in json.dumps(item)


def test_submit_requires_live_and_explicit_uncapped_ack_before_client_setup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, _ = fixture_state(tmp_path)

    def forbidden_client(*args: Any, **kwargs: Any) -> Any:
        pytest.fail("Missing submission flags must not construct a cloud client.")

    monkeypatch.setattr(native, "azure_gateway", forbidden_client)
    for extra in ([], ["--live"], ["--accept-uncapped-judge-cost"]):
        assert native.main(["submit", "--state", str(path), *extra]) == 1


def test_submit_saves_each_id_immediately_and_makes_exactly_one_run(tmp_path: Path) -> None:
    path, state = fixture_state(tmp_path)
    gateway = FakeGateway(path)
    state.uncapped_cost_acknowledged = True
    native.submit(path, state, gateway)
    saved = native.NativeState.model_validate_json(path.read_bytes())
    assert saved.eval_id == "eval_fixture"
    assert saved.run_id == "run_fixture"
    assert saved.report_url == "https://ai.azure.com/evaluations/fixture"
    assert saved.stage == "run_created"
    assert gateway.calls == ["create_eval", "create_run"]
    with pytest.raises(native.NativeError, match="do not recreate"):
        native.submit(path, saved, gateway)
    assert gateway.calls == ["create_eval", "create_run"]


@pytest.mark.parametrize(
    "failure,stage,expected_calls",
    [
        ("eval", "eval_pending", ["create_eval"]),
        ("run", "run_pending", ["create_eval", "create_run"]),
    ],
)
def test_uncertain_submission_is_durable_sanitized_and_never_retried(
    tmp_path: Path, failure: str, stage: str, expected_calls: list[str]
) -> None:
    path, state = fixture_state(tmp_path)
    gateway = FakeGateway(path, fail=failure)
    state.uncapped_cost_acknowledged = True
    with pytest.raises(native.NativeError, match="No automatic retry") as error:
        native.submit(path, state, gateway)
    saved = native.NativeState.model_validate_json(path.read_bytes())
    assert saved.stage == stage
    assert "SECRET" not in str(error.value) + path.read_text()
    if failure == "run":
        assert saved.eval_id == "eval_fixture"
    with pytest.raises(native.NativeError, match="do not recreate"):
        native.submit(path, saved, gateway)
    assert gateway.calls == expected_calls


def test_repeated_read_only_polls_preserve_failure_denominator(tmp_path: Path) -> None:
    path, state = fixture_state(tmp_path)
    state.eval_id = "eval_fixture"
    state.run_id = "run_fixture"
    state.stage = "run_created"
    gateway = FakeGateway(path)
    native.read_once(path, state, gateway)
    native.read_once(path, state, gateway)
    assert gateway.calls == ["read_run", "read_run"]
    assert state.last_snapshot is not None
    assert state.last_snapshot["result_counts"]["total"] == 2
    assert state.last_snapshot["result_counts"]["errored"] == 1
    assert state.last_snapshot["actual_cost_usd"] is None


def test_read_rejects_other_operation_without_overwriting_snapshot(tmp_path: Path) -> None:
    path, state = fixture_state(tmp_path)
    state.eval_id = "eval_fixture"
    state.run_id = "run_fixture"
    gateway = FakeGateway(path, fail="wrong_operation")
    with pytest.raises(native.NativeError, match="Read failed"):
        native.read_once(path, state, gateway)
    assert state.last_snapshot is None


def test_state_lock_prevents_simultaneous_submissions(tmp_path: Path) -> None:
    path, _ = fixture_state(tmp_path)
    with native.locked_state(path), pytest.raises(native.NativeError, match="receipt lock"):
        with native.locked_state(path):
            pytest.fail("A second process must not enter the locked receipt.")


def test_report_urls_never_persist_credentials() -> None:
    assert native.safe_url("https://secret@example.com/report") is None
    assert native.safe_url("https://example.com/report?sig=SECRET") is None
    assert native.safe_url("https://ai.azure.com/report") == "https://ai.azure.com/report"


def test_sdk_contract_pins_real_evaluator_schema_and_inline_actual_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import azure.ai.projects
    import azure.identity

    path, state = fixture_state(tmp_path)
    captured: dict[str, Any] = {}

    def create_eval(**kwargs: Any) -> SimpleNamespace:
        captured["eval"] = kwargs
        return SimpleNamespace(id="eval_fixture")

    def create_run(**kwargs: Any) -> SimpleNamespace:
        captured["run"] = kwargs
        return SimpleNamespace(id="run_fixture", report_url="https://ai.azure.com/report")

    client = SimpleNamespace(
        evals=SimpleNamespace(create=create_eval, runs=SimpleNamespace(create=create_run))
    )

    def openai_client(**kwargs: Any) -> AbstractContextManager[Any]:
        captured["client_options"] = kwargs
        return nullcontext(client)

    def project_client(**kwargs: Any) -> AbstractContextManager[Any]:
        captured["project_options"] = kwargs
        return nullcontext(SimpleNamespace(get_openai_client=openai_client))

    monkeypatch.setattr(azure.ai.projects, "AIProjectClient", project_client)
    monkeypatch.setattr(
        azure.identity, "AzureCliCredential", lambda **kwargs: nullcontext(object())
    )
    monkeypatch.setenv(
        "AZURE_FOUNDRY_PROJECT_ENDPOINT",
        "https://unit-tests.services.ai.azure.com/api/projects/unit-tests",
    )
    state.uncapped_cost_acknowledged = True
    with native.azure_gateway(tmp_path / "no-env-file", state) as gateway:
        native.submit(path, state, gateway)
    assert captured["client_options"]["max_retries"] == 0
    assert captured["project_options"]["retry_total"] == 0
    criterion = captured["eval"]["testing_criteria"][0]
    assert criterion["evaluator_name"] == "builtin.groundedness"
    assert criterion["evaluator_version"] == "18"
    assert criterion["initialization_parameters"] == {"deployment_name": "case-prep-mini"}
    assert criterion["data_mapping"] == {
        "query": "{{item.query}}",
        "response": "{{item.response}}",
        "context": "{{item.context}}",
    }
    source = captured["run"]["data_source"]
    assert source["type"] == "jsonl"
    assert source["source"]["type"] == "file_content"
    assert len(source["source"]["content"]) == 2
    assert [row["item"]["response"] for row in source["source"]["content"]] == [
        row.response for row in state.selected_rows
    ]
    assert "AUTHORED_EXPECTED_MUST_NOT_REACH_JUDGE" not in json.dumps(source)
