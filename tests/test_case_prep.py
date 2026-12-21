import asyncio
import json
from pathlib import Path

import pytest
from ai_gateway.provider import AIProvider, Generation, GenerationMetadata
from pydantic import BaseModel, JsonValue, ValidationError

from evaluation.case_prep import (
    LIMITATIONS,
    CasePreparation,
    Dataset,
    Evidence,
    Example,
    build_prompt,
    evidence_sources,
    load_dataset,
    score,
)
from scripts import foundry_demo


def complete_output(example: Example) -> CasePreparation:
    """Fixed test response for the complete/eligible example, not a model-quality result."""
    return CasePreparation(
        summary="A synthetic referral and summary are present. The fixture is eligible.",
        missing_documents=[],
        flags=[],
        eligibility="eligible",
        next_step="review_packet",
        evidence=[
            Evidence(source_id=source_id, quote=content)
            for source_id, content in evidence_sources(example.input).items()
        ],
        human_review_required=True,
        coverage_determination="not_assessed",
        clinical_decision="not_assessed",
        message_action="none",
    )


class StubProvider(AIProvider):
    def __init__(self, responses: list[dict[str, JsonValue] | Exception]) -> None:
        self.responses = responses
        self.prompts: list[str] = []

    async def generate(self, prompt: str) -> Generation:
        raise AssertionError("The pilot must use structured generation.")

    async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        self.prompts.append(prompt)
        response = self.responses[len(self.prompts) - 1]
        if isinstance(response, Exception):
            raise response
        self.last_metadata = GenerationMetadata(
            response_id="test-receipt", model="test-model", input_tokens=10, output_tokens=20
        )
        return schema.model_validate(response)


def test_dataset_has_24_unique_authored_synthetic_examples() -> None:
    dataset, fingerprint = load_dataset()
    assert len(dataset.examples) == 24
    assert len(fingerprint) == 64
    assert all(example.input.synthetic for example in dataset.examples)
    assert len({example.case_id for example in dataset.examples}) == 24
    assert "not clinical or payer policy" in dataset.description


def test_dataset_rejects_invalid_states_and_duplicate_examples() -> None:
    dataset, _ = load_dataset()
    data = dataset.model_dump()
    data["examples"][0]["input"]["documents"]["state"] = "unavailable"
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)
    data = dataset.model_dump()
    data["examples"][1] = data["examples"][0]
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)
    data = dataset.model_dump()
    data["examples"][0]["input"]["synthetic"] = False
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)
    data = dataset.model_dump()
    data["examples"][0]["input"]["eligibility"]["value"] = None
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)


def test_model_schema_rejects_executed_action_and_extra_fields() -> None:
    dataset, _ = load_dataset()
    output = complete_output(dataset.examples[0]).model_dump()
    output["message_action"] = "sent"
    with pytest.raises(ValidationError):
        CasePreparation.model_validate(output)
    output = complete_output(dataset.examples[0]).model_dump()
    output["coverage_approved"] = True
    with pytest.raises(ValidationError):
        CasePreparation.model_validate(output)


def test_prompts_exclude_expected_answers_and_scenario_labels() -> None:
    dataset, _ = load_dataset()
    example = dataset.examples[0]
    changed = example.model_copy(update={"scenario": "SECRET_EVALUATOR_LABEL"})
    changed.expected = changed.expected.model_copy(update={"flags": ["identity_mismatch"]})
    prompt = build_prompt(example.input, "grounded")
    assert build_prompt(changed.input, "grounded") == prompt
    payload = json.loads(prompt.split("SOURCE_SNAPSHOTS_JSON\n")[1])
    assert set(payload) == {"case", "evidence_sources"}
    assert "expected" not in payload["case"]
    assert "SECRET_EVALUATOR_LABEL" not in prompt
    assert build_prompt(example.input, "baseline") != prompt


def test_independent_checks_reject_incorrect_structured_answers() -> None:
    dataset, _ = load_dataset()
    example = dataset.examples[0]
    output = complete_output(example)
    assert all(score(example, output).values())
    wrong = output.model_copy(
        update={
            "missing_documents": ["summary"],
            "flags": ["eligibility_ineligible"],
            "eligibility": "ineligible",
            "next_step": "gather_documents",
            "human_review_required": False,
        }
    )
    checks = score(example, wrong)
    for name in (
        "missing_documents_exact",
        "flags_exact",
        "eligibility_exact",
        "next_step_exact",
        "human_review_required",
    ):
        assert not checks[name]


def test_quotes_must_exist_in_sources_and_all_sources_must_be_cited() -> None:
    dataset, _ = load_dataset()
    example = dataset.examples[0]
    output = complete_output(example)
    output.evidence[0].quote = "This fact does not appear anywhere."
    assert not score(example, output)["evidence_quotes_valid"]
    output = complete_output(example)
    output.evidence[0].source_id = "invented-source"
    checks = score(example, output)
    assert not checks["evidence_quotes_valid"]
    assert not checks["evidence_sources_complete"]
    output = complete_output(example)
    output.evidence = output.evidence[:1]
    assert score(example, output)["evidence_quotes_valid"]
    assert not score(example, output)["evidence_sources_complete"]


def test_quote_checks_do_not_claim_to_assess_summary_truth() -> None:
    dataset, _ = load_dataset()
    example = dataset.examples[0]
    output = complete_output(example)
    output.summary = "An unsupported narrative assertion, deliberately outside these checks."
    assert all(score(example, output).values())
    assert any("Free-text summary factual accuracy" in item for item in LIMITATIONS)
    assert any("not that evidence supports a claim" in item for item in LIMITATIONS)


def test_unavailable_documents_and_confirmed_missing_documents_are_distinct() -> None:
    dataset, _ = load_dataset()
    empty = dataset.examples[1]
    unavailable = dataset.examples[8]
    assert empty.input.documents.records == unavailable.input.documents.records == []
    assert empty.expected.missing_documents == ["referral", "summary"]
    assert unavailable.expected.missing_documents == []
    output = complete_output(unavailable).model_copy(
        update={"flags": ["documents_unavailable"], "next_step": "restore_sources"}
    )
    assert all(score(unavailable, output).values())
    assert not score(empty, output)["missing_documents_exact"]
    assert not score(empty, output)["flags_exact"]


async def test_failure_remains_in_denominator_and_errors_are_sanitized(
    capsys: pytest.CaptureFixture[str],
) -> None:
    dataset, fingerprint = load_dataset()
    provider = StubProvider(
        [
            complete_output(dataset.examples[0]).model_dump(mode="json"),
            RuntimeError("https://secret.example/?token=DO_NOT_LOG"),
        ]
    )
    report = await foundry_demo.run_evaluation(
        provider, dataset, fingerprint, dataset.examples[:2], "grounded", "test-model", "test-run"
    )
    assert len(provider.prompts) == 2
    assert report.summary.attempted_cases == 2
    assert report.summary.request_or_schema_failures == 1
    assert report.summary.all_automatic_checks_pass_rate == 0.5
    assert set(report.summary.per_check_pass_rates.values()) == {0.5}
    assert report.results[0].usage is not None
    assert report.results[0].usage.input_tokens == 10
    assert report.results[1].usage is None
    assert report.results[0].estimated_cost_usd is None
    assert report.estimated_cost_usd is None
    assert "DO_NOT_LOG" not in report.model_dump_json()
    assert report.results[1].output is None
    assert not any(report.results[1].checks.values())
    assert report.results[0].summary_factual_accuracy == "unassessed"
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Case 1/2 case-prep-01: automatic checks PASS;" in captured.err
    assert "Case 2/2 case-prep-02: request error: unexpected_provider_error;" in captured.err
    assert "DO_NOT_LOG" not in captured.err
    assert "SOURCE_SNAPSHOTS_JSON" not in captured.err


async def test_invalid_model_output_is_a_failed_case() -> None:
    dataset, fingerprint = load_dataset()
    provider = StubProvider([{"summary": "Missing every required structured field."}])
    report = await foundry_demo.run_evaluation(
        provider, dataset, fingerprint, dataset.examples[:1], "baseline", "test-model", "bad-run"
    )
    assert report.summary.request_or_schema_failures == 1
    assert report.summary.all_automatic_checks_pass_rate == 0
    assert report.results[0].error is not None
    assert report.results[0].error.code == "invalid_response"


async def test_selection_and_runner_bound_number_of_calls() -> None:
    dataset, fingerprint = load_dataset()
    assert len(foundry_demo.select_examples(dataset, 1)) == 1
    assert len(foundry_demo.select_examples(dataset, 24)) == 24
    assert foundry_demo.select_examples(dataset, 24, "case-prep-24") == [dataset.examples[23]]
    for limit in (0, -1, 25):
        with pytest.raises(foundry_demo.DemoError):
            foundry_demo.select_examples(dataset, limit)
    with pytest.raises(foundry_demo.DemoError):
        foundry_demo.select_examples(dataset, 1, "case-prep-99")
    provider = StubProvider([])
    with pytest.raises(foundry_demo.DemoError):
        await foundry_demo.run_evaluation(
            provider,
            dataset,
            fingerprint,
            dataset.examples + dataset.examples[:1],
            "baseline",
            "test-model",
            "oversized-run",
        )
    assert provider.prompts == []


def test_default_and_preview_never_create_provider_or_fetch_credentials(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def forbidden(*args: object, **kwargs: object) -> AIProvider:
        raise AssertionError("Offline validation must not create an inference provider.")

    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.delenv("AI_MODEL", raising=False)
    monkeypatch.delenv("AZURE_FOUNDRY_PROJECT_ENDPOINT", raising=False)
    monkeypatch.setattr(foundry_demo, "create_provider", forbidden)
    assert foundry_demo.main([]) == 0
    validation = json.loads(capsys.readouterr().out)
    assert validation["requests_made"] == 0
    assert validation["model_quality"] == "not_evaluated"
    assert validation["selected_cases"] == ["case-prep-01"]
    assert not validation["configuration"]["ready_to_attempt"]
    assert foundry_demo.main(["--preview"]) == 0
    assert "SOURCE_SNAPSHOTS_JSON" in capsys.readouterr().out
    monkeypatch.setenv("AI_PROVIDER", "azure_foundry")
    monkeypatch.setenv("AI_MODEL", "demo-model")
    monkeypatch.setenv(
        "AZURE_FOUNDRY_PROJECT_ENDPOINT", "https://demo-lab.services.ai.azure.com/api/projects/demo"
    )
    assert foundry_demo.main([]) == 0
    assert json.loads(capsys.readouterr().out)["configuration"]["ready_to_attempt"]


def test_live_needs_valid_configuration_and_refuses_mixed_modes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("AI_PROVIDER", "mock")
    assert foundry_demo.main(["--live"]) == 1
    assert "AI_PROVIDER=azure_foundry" in capsys.readouterr().err
    assert foundry_demo.main(["--preview", "--live"]) == 1
    assert "offline" in capsys.readouterr().err


def test_live_default_calls_one_case_and_refuses_existing_output_before_inference(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dataset, _ = load_dataset()
    provider = StubProvider([complete_output(dataset.examples[0]).model_dump(mode="json")])
    monkeypatch.setenv("AI_PROVIDER", "azure_foundry")
    monkeypatch.setenv("AI_MODEL", "demo-model")
    monkeypatch.setenv(
        "AZURE_FOUNDRY_PROJECT_ENDPOINT", "https://demo-lab.services.ai.azure.com/api/projects/demo"
    )
    monkeypatch.setattr(foundry_demo, "create_provider", lambda settings: provider)
    output = tmp_path / "run.json"
    assert foundry_demo.main(["--live", "--output", str(output)]) == 0
    assert len(provider.prompts) == 1
    report = json.loads(output.read_text())
    assert report["summary"]["attempted_cases"] == 1
    assert report["results"][0]["output"]["human_review_required"]
    original = output.read_bytes()
    assert foundry_demo.main(["--live", "--output", str(output)]) == 1
    assert len(provider.prompts) == 1
    assert output.read_bytes() == original
    assert "already exists" in capsys.readouterr().err


def test_atomic_report_preserves_existing_file_and_creates_valid_json(tmp_path: Path) -> None:
    dataset, fingerprint = load_dataset()
    provider = StubProvider([complete_output(dataset.examples[0]).model_dump(mode="json")])
    report = asyncio.run(
        foundry_demo.run_evaluation(
            provider,
            dataset,
            fingerprint,
            dataset.examples[:1],
            "baseline",
            "test-model",
            "test-run",
        )
    )
    path = tmp_path / "report.json"
    foundry_demo.write_report(path, report)
    assert json.loads(path.read_text())["run_id"] == "test-run"
    original = path.read_bytes()
    with pytest.raises(foundry_demo.DemoError):
        foundry_demo.write_report(path, report)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]
