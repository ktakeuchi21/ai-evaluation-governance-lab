import json
from pathlib import Path
from unittest.mock import patch

import pytest
from ai_gateway.foundry import FoundryProvider

from evaluation.case_prep import CasePreparation, build_prompt, digest, load_dataset
from scripts.benchmark_models import DATASETS, augment, main

MODELS = ["--deployment", "small", "--deployment", "large"]
CAPS = ["--live", "--max-requests", "144", "--max-output-tokens", "999"]
STRATEGIES = ["--strategy", "direct", "--strategy", "retrieval", "--strategy", "tools"]
VARIANTS = ["--variant", "grounded", "--variant", "baseline"]


def test_dry_run(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    with patch("scripts.benchmark_models.BenchmarkProvider") as provider:
        assert main(MODELS + VARIANTS + STRATEGIES + ["--output-dir", str(tmp_path)]) == 0
        provider.assert_not_called()
    plan = json.loads(capsys.readouterr().out)
    assert plan["requests_made"] == 0
    assert plan["planned_requests"] == 144
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "args",
    [
        ["--live"],
        ["--live", "--max-requests", "24"],
        ["--live", "--max-output-tokens", "512"],
        ["--live", "--max-requests", "23", "--max-output-tokens", "1024"],
        ["--live", "--max-requests", "289", "--max-output-tokens", "512"],
        ["--live", "--max-requests", "24", "--max-output-tokens", "16385"],
        ["--live", "--max-requests", "24", "--max-output-tokens", "0"],
        CAPS + ["--deployment", "small"],
        CAPS + ["--deployment", "../invalid"],
    ],
)
def test_refuses_unbounded_or_invalid_plans(args: list[str]) -> None:
    with patch("scripts.benchmark_models.BenchmarkProvider") as provider:
        assert main(MODELS + args) == 1
        provider.assert_not_called()


def test_snapshot_tools_filter_records_and_report_conflict() -> None:
    dataset, _ = load_dataset(DATASETS["holdout"][0])
    row = next(row for row in dataset.examples if row.case_id == "case-prep-31")
    base = build_prompt(row.input, "grounded")
    trace = augment(row.input, base, "tools")
    payload = json.loads(trace.actual_prompt.split("\nTOOLS_JSON\n")[1])
    assert payload["checks"]["identity_conflict"]
    assert trace.retrieved_source_ids == [
        d.source_id
        for d in row.input.documents.records
        if d.patient_id == row.input.patient_id and d.kind in ("summary", "referral")
    ]
    assert "expected" not in payload


def test_reports_match_mocked_provider_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_PROVIDER", "azure_foundry")
    monkeypatch.setenv("AI_MODEL", "unused-default")
    monkeypatch.setenv(
        "AZURE_FOUNDRY_PROJECT_ENDPOINT",
        "https://lab-demo.services.ai.azure.com/api/projects/case-prep",
    )
    monkeypatch.setenv("AZURE_FOUNDRY_MAX_OUTPUT_TOKENS", "5000")
    recorded = next((DATASETS["holdout"][0].parents[1] / "recorded").glob("*043616*.json"))
    output = CasePreparation.model_validate(
        json.loads(recorded.read_text())["results"][0]["output"]
    )
    actual: list[tuple[str, int, str]] = []

    async def stand_in(
        provider: FoundryProvider, prompt: str, schema: type[CasePreparation]
    ) -> CasePreparation:
        actual.append((provider.model, provider.settings.max_output_tokens, prompt))
        return output

    with patch.object(FoundryProvider, "generate_structured", stand_in):
        assert main(MODELS + CAPS + STRATEGIES + VARIANTS + ["--output-dir", str(tmp_path)]) == 0

    reports = [json.loads(path.read_text()) for path in tmp_path.glob("*.json")]
    assert len(reports) == 12
    assert len(actual) == 144
    assert {report["deployment"] for report in reports} == {"small", "large"}
    dataset, sha = load_dataset(DATASETS["holdout"][0])
    for report in reports:
        assert report["dataset_sha256"] == sha
        for row, example in zip(report["results"], dataset.examples, strict=True):
            base = build_prompt(example.input, report["variant"])
            assert row["prompt"] == base
            assert row["prompt_sha256"] == digest(base)
            target = base
            if "strategy" in report:
                target = row["actual_prompt"]
                assert row["actual_prompt_sha256"] == digest(target) != digest(base)
                strategy = report["strategy"]
                payload = json.loads(
                    target.removeprefix(base + "\n" + strategy.upper() + "_JSON\n")
                )
                assert row["retrieved_source_ids"] == payload["retrieved_source_ids"]
                assert ("checks" in payload) == (strategy == "tools")
            actual.remove((report["deployment"], 999, target))
    assert not actual
