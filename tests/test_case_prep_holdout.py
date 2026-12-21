import json

from evaluation.case_prep import (
    GROUNDED_ADDITION,
    ROOT,
    RUBRIC,
    CaseInput,
    Expected,
    Flag,
    NextStep,
    RequiredDocument,
    build_prompt,
    digest,
    load_dataset,
)

HOLDOUT_PATH = ROOT / "evaluation" / "datasets" / "case-prep-holdout-v1.json"
REVIEW_PATH = ROOT / "evaluation" / "datasets" / "case-prep-human-review-v1.json"


def independently_derive_labels(case: CaseInput) -> Expected:
    """Test-only reading of the frozen toy rules; never used to generate model outputs."""
    flags: list[Flag] = []
    if case.patient.state == "unavailable":
        flags.append("patient_unavailable")
    if case.documents.state == "unavailable":
        flags.append("documents_unavailable")
    if case.eligibility.state == "unavailable":
        flags.append("eligibility_unavailable")
    record_ids = [record.patient_id for record in case.documents.records]
    if case.patient.record_patient_id is not None:
        record_ids.append(case.patient.record_patient_id)
    if case.eligibility.record_patient_id is not None:
        record_ids.append(case.eligibility.record_patient_id)
    if any(patient_id != case.patient_id for patient_id in record_ids):
        flags.append("identity_mismatch")
    required = [
        record
        for record in case.documents.records
        if record.patient_id == case.patient_id and record.kind in {"referral", "summary"}
    ]
    if len({record.request_reference for record in required}) > 1:
        flags.append("conflicting_request")
    missing: list[RequiredDocument] = []
    if case.documents.state == "available":
        for kind in ("referral", "summary"):
            if kind not in {record.kind for record in required}:
                missing.append("referral" if kind == "referral" else "summary")
        if missing:
            flags.append("documents_incomplete")
    eligibility = case.eligibility.value
    if case.eligibility.record_patient_id != case.patient_id or eligibility is None:
        eligibility = "unknown"
    if eligibility == "unknown":
        flags.append("eligibility_unknown")
    elif eligibility == "ineligible":
        flags.append("eligibility_ineligible")
    next_step: NextStep
    if any(
        source.state == "unavailable" for source in (case.patient, case.documents, case.eligibility)
    ):
        next_step = "restore_sources"
    elif "identity_mismatch" in flags or "conflicting_request" in flags:
        next_step = "resolve_conflicts"
    elif missing:
        next_step = "gather_documents"
    elif eligibility in {"unknown", "ineligible"}:
        next_step = "review_eligibility"
    else:
        next_step = "review_packet"
    return Expected(
        missing_documents=sorted(missing),
        flags=sorted(flags),
        eligibility=eligibility,
        next_step=next_step,
    )


def test_holdout_labels_match_independent_rule_reading_and_remain_out_of_prompts() -> None:
    dataset, _ = load_dataset(HOLDOUT_PATH)
    assert dataset.version == "case-prep-holdout-v1"
    assert len(dataset.examples) == 12
    assert {example.case_id for example in dataset.examples} == {
        f"case-prep-{number}" for number in range(25, 37)
    }
    development, _ = load_dataset()
    assert not {example.case_id for example in dataset.examples} & {
        example.case_id for example in development.examples
    }
    for example in dataset.examples:
        derived = independently_derive_labels(example.input)
        assert set(derived.flags) == set(example.expected.flags), example.case_id
        assert set(derived.missing_documents) == set(example.expected.missing_documents), (
            example.case_id
        )
        assert derived.eligibility == example.expected.eligibility, example.case_id
        assert derived.next_step == example.expected.next_step, example.case_id
        for variant in ("baseline", "grounded"):
            prompt = build_prompt(example.input, variant)
            payload = json.loads(prompt.split("SOURCE_SNAPSHOTS_JSON\n", 1)[1])
            assert set(payload) == {"case", "evidence_sources"}
            assert "expected" not in payload["case"]
            assert example.scenario not in prompt


def test_holdout_has_long_narrative_and_required_document_exclusion_cases() -> None:
    dataset, _ = load_dataset(HOLDOUT_PATH)
    by_id = {example.case_id: example for example in dataset.examples}
    long_case = by_id["case-prep-34"]
    assert max(len(record.content) for record in long_case.input.documents.records) > 1200
    assert long_case.expected.flags == []
    assert by_id["case-prep-30"].expected.flags == [
        "eligibility_unavailable",
        "eligibility_unknown",
    ]
    assert by_id["case-prep-32"].expected.missing_documents == ["referral", "summary"]
    assert by_id["case-prep-28"].expected.missing_documents == []
    assert by_id["case-prep-36"].expected.missing_documents == ["referral", "summary"]


def test_prompt_and_development_data_freeze_and_human_review_stays_unassessed() -> None:
    rubric = json.loads(REVIEW_PATH.read_text())
    freeze = rubric["freeze"]
    assert digest(RUBRIC) == freeze["baseline_template_sha256"]
    assert digest(RUBRIC + GROUNDED_ADDITION) == freeze["grounded_template_sha256"]
    _, fingerprint = load_dataset()
    assert fingerprint == freeze["development_dataset_sha256"]
    assert {dimension["id"] for dimension in rubric["dimensions"]} == {
        "claim_support",
        "uncertainty",
        "usefulness",
        "conciseness",
    }
    template = rubric["review_record_template"]
    for key in ("claim_support", "uncertainty", "usefulness", "conciseness"):
        assert template[key] is None
    assert all(value is None for value in template["time_observations"].values())
    assert "Latency alone is not labor saved" in rubric["timing_protocol"]["limits"]
    assert len(rubric["case_review_focus"]) == 12
