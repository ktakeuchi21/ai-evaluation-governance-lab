"""Strict HTTP contracts for the isolated, local evaluation workbench."""

from typing import Literal

from pydantic import Field

from evaluation.case_prep import CaseInput, Dataset, Expected, Record, Variant
from scripts.foundry_demo import CaseResult, RunReport

JobState = Literal["queued", "running", "completed", "failed", "cancelled", "interrupted"]


class ReviewInput(Record):
    usefulness: Literal["useful", "needs_edit", "unsupported"]
    claim_support: Literal["supported", "unsupported", "uncertain"]
    concise: bool
    note: str = Field(default="", max_length=4000)
    review_seconds: float | None = Field(default=None, ge=0, le=86400, allow_inf_nan=False)


class Review(ReviewInput):
    run_id: str
    case_id: str
    updated_at: str
    revision: int
    timing_method: Literal["browser_stopwatch_unverified", "not_recorded"]


class RunCard(Record):
    run_id: str
    started_at: str
    provider: str
    deployment: str
    dataset_version: str
    dataset_sha256: str
    prompt_version: str
    variant: Variant
    source: Literal["recorded", "live"]
    status: JobState
    total_cases: int
    attempted_count: int
    automatic_pass_count: int
    request_or_schema_failures: int
    review_count: int
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: float | None = None
    price_profile: str | None = None
    estimate_note: str | None = None
    job_id: str | None


class RunList(Record):
    runs: list[RunCard]


class SnapshotCase(Record):
    case_id: str
    scenario: str
    expected: Expected


class RunDetail(Record):
    run: RunCard
    report: RunReport
    reviews: list[Review]
    dataset_match: bool
    snapshot_cases: list[SnapshotCase]


class CaseDetail(Record):
    run_id: str
    case_id: str
    scenario: str
    input: CaseInput
    expected: Expected
    evidence_sources: dict[str, str]
    result: CaseResult | None
    review: Review | None


class Reviews(Record):
    reviews: list[Review]


class JobInput(Record):
    request_id: str = Field(pattern=r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")
    dataset_version: Literal["case-prep-v1", "case-prep-holdout-v1"] = "case-prep-v1"
    variant: Variant
    limit: int = Field(ge=1, le=24)
    max_output_tokens: int = Field(default=4096, ge=128, le=4096)
    acknowledge_cost: Literal[True]


class Job(Record):
    job_id: str
    run_id: str
    request_id: str
    state: JobState
    variant: Variant
    total_cases: int
    completed_cases: int
    started_cases: int = 0
    current_case_id: str | None = None
    max_output_tokens: int
    planning_estimate_usd: float
    estimate_note: str
    created_at: str
    updated_at: str
    error: str | None


class ProviderConfiguration(Record):
    provider: Literal["azure_foundry"] = "azure_foundry"
    deployment: str
    ready_to_attempt: bool
    detail: str


class DatasetConfiguration(Record):
    version: str
    sha256: str
    case_count: int


class PromptConfiguration(Record):
    variant: Variant
    version: str
    label: str


class Limits(Record):
    max_cases: int = 24
    max_output_tokens: int = 4096
    max_active_jobs: int = 1


class Pricing(Record):
    currency: Literal["USD"] = "USD"
    per_case_planning_estimate_usd: float = 0.02
    profile: str
    input_usd_per_million: float = 0.25
    output_usd_per_million: float = 2
    verified_at: str = "2026-10-09"
    source_url: str
    estimate_note: str


class Configuration(Record):
    dataset: DatasetConfiguration
    datasets: list[DatasetConfiguration]
    prompts: list[PromptConfiguration]
    provider: ProviderConfiguration
    limits: Limits
    pricing: Pricing
    active_job: Job | None
    limitations: list[str]


class DatasetDetail(Record):
    dataset: Dataset
    sha256: str
