import argparse
import json
from pathlib import Path

import pytest

from evaluation.case_prep import (
    DATASET_PATH,
    ROOT,
    CasePreparation,
    Evidence,
    Example,
    build_prompt,
    digest,
    evidence_sources,
    load_dataset,
    score,
)
from scripts.export_foundry_eval import (
    ExportError,
    build_export,
    local_path,
    main,
    write_export,
)
from scripts.foundry_demo import CaseError, CaseResult, RunReport, summarize


def stored_output(example: Example) -> CasePreparation:
    """An explicit stored-output test fixture, not an inference result."""
    return CasePreparation(
        summary="A synthetic referral and summary are present; the fixture is eligible.",
        missing_documents=[],
        flags=[],
        eligibility="eligible",
        next_step="review_packet",
        evidence=[
            Evidence(source_id=source_id, quote=text)
            for source_id, text in evidence_sources(example.input).items()
        ],
        human_review_required=True,
        coverage_determination="not_assessed",
        clinical_decision="not_assessed",
        message_action="none",
    )


def stored_report(
    path: Path,
    *,
    run_id: str = "unit-fixture-run",
    dataset_path: Path = DATASET_PATH,
    fail_second: bool = False,
) -> RunReport:
    dataset, fingerprint = load_dataset(dataset_path)
    results: list[CaseResult] = []
    for index, example in enumerate(dataset.examples[:2]):
        output = None if fail_second and index == 1 else stored_output(example)
        prompt = build_prompt(example.input, "baseline")
        results.append(
            CaseResult(
                case_id=example.case_id,
                prompt=prompt,
                prompt_sha256=digest(prompt),
                output=output,
                error=CaseError(code="timeout", detail="Omitted raw error.")
                if output is None
                else None,
                latency_seconds=0.01,
                usage=None,
                checks=score(example, output),
            )
        )
    report = RunReport(
        run_id=run_id,
        started_at="2026-10-10T00:00:00+00:00",
        deployment="unit-fixture-model",
        dataset_version=dataset.version,
        dataset_sha256=fingerprint,
        variant="baseline",
        results=results,
        summary=summarize(results),
        limitations=["Explicit test fixture only."],
    )
    path.write_text(report.model_dump_json())
    return report


def test_export_preserves_actual_summary_and_sources_with_explicit_query_scope(
    tmp_path: Path,
) -> None:
    path = tmp_path / "report.json"
    report = stored_report(path)
    rows, manifest = build_export([path])
    assert len(rows) == 2
    assert len({row.item_id for row in rows}) == 2
    assert manifest.attempted_cases == manifest.exported_cases == 2
    assert manifest.omitted_cases == []
    for row, result in zip(rows, report.results, strict=True):
        assert result.output is not None
        assert row.response == result.output.summary
        assert row.original_prompt == result.prompt
        assert row.prompt_sha256 == digest(result.prompt)
        assert row.response_sha256 == digest(result.output.summary)
        assert row.source_report_sha256 == digest(path.read_bytes())
        assert row.evaluation_scope == "summary_only"
        assert row.query_origin == "authored_summary_evaluation_query"
        assert "Evaluate only the summary" in row.query
        assert row.query != row.original_prompt
        context = json.loads(row.context)
        assert set(context) == {"case", "evidence_sources"}
        assert "expected" not in context["case"]
        assert row.ground_truth is None
    # A valid structured output that fails local checks is still exported for native review.
    assert not all(report.results[1].checks.values())
    assert rows[1].case_id == report.results[1].case_id


def test_failure_is_omitted_without_fake_response_but_preserved_in_manifest(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    stored_report(path, fail_second=True)
    rows, manifest = build_export([path])
    assert len(rows) == 1
    assert manifest.attempted_cases == 2
    assert manifest.exported_cases == 1
    assert len(manifest.omitted_cases) == 1
    assert manifest.omitted_cases[0].case_id == "case-prep-02"
    assert manifest.omitted_cases[0].reason == "request_or_schema_failure"
    assert manifest.source_reports[0].omitted_cases == 1
    assert all("Omitted raw error" not in row.model_dump_json() for row in rows)


def test_optional_reference_join_is_hash_bound_and_honors_holdout_version(tmp_path: Path) -> None:
    path = tmp_path / "holdout-report.json"
    holdout = ROOT / "evaluation" / "datasets" / "case-prep-holdout-v1.json"
    report = stored_report(path, dataset_path=holdout)
    rows, _ = build_export([path], [holdout])
    dataset, _ = load_dataset(holdout)
    assert rows[0].dataset_version == "case-prep-holdout-v1"
    assert rows[0].ground_truth_kind == "authored_structured_rubric_json"
    assert json.loads(rows[0].ground_truth or "null") == dataset.examples[0].expected.model_dump()
    assert "ground_truth" not in rows[0].original_prompt
    with pytest.raises(ExportError, match="No matching reference"):
        build_export([path], [DATASET_PATH])
    report.dataset_sha256 = "bad-hash"
    path.write_text(report.model_dump_json())
    with pytest.raises(ExportError, match="dataset hash differs"):
        build_export([path], [holdout])


def test_tampered_prompt_context_counts_and_duplicate_runs_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    report = stored_report(path)
    with pytest.raises(ExportError, match="more than once"):
        build_export([path, path])
    report.results[0].prompt_sha256 = "not-the-hash"
    path.write_text(report.model_dump_json())
    with pytest.raises(ExportError, match="prompt hash"):
        build_export([path])
    report = stored_report(path)
    report.results[0].prompt = report.results[0].prompt.replace(
        "Invented referral", "Altered referral", 1
    )
    report.results[0].prompt_sha256 = digest(report.results[0].prompt)
    path.write_text(report.model_dump_json())
    with pytest.raises(ExportError, match="evidence text|frozen prompt"):
        build_export([path])
    report = stored_report(path)
    report.summary.attempted_cases = 99
    path.write_text(report.model_dump_json())
    with pytest.raises(ExportError, match="summary counts"):
        build_export([path])


def test_export_writes_jsonl_manifest_and_never_overwrites(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    stored_report(path, fail_second=True)
    rows, manifest = build_export([path])
    destination = tmp_path / "native.jsonl"
    manifest_path = write_export(destination, rows, manifest)
    exported_rows = [json.loads(line) for line in destination.read_text().splitlines()]
    assert len(exported_rows) == 1
    assert "ground_truth" not in exported_rows[0]
    saved_manifest = json.loads(manifest_path.read_text())
    assert saved_manifest["data_sha256"] == digest(destination.read_bytes())
    assert saved_manifest["attempted_cases"] == 2
    original = destination.read_bytes()
    with pytest.raises(ExportError, match="already exists"):
        write_export(destination, rows, manifest)
    assert destination.read_bytes() == original


@pytest.mark.parametrize(
    "path", ["https://example.com/run.json", "file:///tmp/run.json", "//host/run"]
)
def test_only_local_paths_are_accepted(path: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError, match="local filesystem"):
        local_path(path)


def test_export_cli_is_offline_and_keeps_validation_errors_private(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = tmp_path / "report.json"
    stored_report(report)
    output = tmp_path / "native.jsonl"
    assert main([str(report), "--output", str(output)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["model_requests_made"] == 0
    assert result["ready_for_dataset_evaluation"]
    report.write_text('{"secret": "DO_NOT_LOG"}')
    assert main([str(report), "--output", str(tmp_path / "invalid.jsonl")]) == 1
    assert "DO_NOT_LOG" not in capsys.readouterr().err
    assert not (tmp_path / "invalid.jsonl").exists()
