"""SQLite owned only by the local evaluation workbench; no simulator database access."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from evaluation.api_models import Job, JobInput, JobState, Review, ReviewInput, RunCard
from evaluation.case_prep import Dataset, Record
from scripts.foundry_demo import CaseResult, RunReport, summarize

PRICE_PROFILE = "gpt5mini-2025-08-07-westus3"
PRICE_SOURCE = (
    "https://prices.azure.com/api/retail/prices?%24filter=productName%20eq%20"
    "%27Azure%20OpenAI%20GPT5%27%20and%20contains%28meterName%2C%27Mini%27%29"
    "%20and%20armRegionName%20eq%20%27westus3%27&currencyCode=USD"
)
ESTIMATE_NOTE = (
    "Planning estimate for GPT-5-mini 2025-08-07, West US 3 Global Standard: "
    "$0.25/M input and $2/M output, all input treated as uncached; rates checked 2026-10-09. "
    "Not an Azure bill, spending cap, or guarantee. Excludes taxes and other services. "
    "The deployment must still use this model and pricing tier."
)
KNOWN_RECORDED_RUNS = frozenset(
    {
        "20261010T035155Z-bfe72b839abd",
        "20261010T035458Z-37eead9b80a8",
        "20261010T040054Z-0d5dd1f32f7d",
        "20261010T043212Z-5a8e5d66a57c",
        "20261010T043616Z-a470a5547669",
    }
)


def now() -> str:
    return datetime.now(UTC).isoformat()


class StorageError(RuntimeError):
    pass


class Conflict(StorageError):
    pass


class NotFound(StorageError):
    pass


class StoredRun(Record):
    report: RunReport
    dataset: Dataset
    selected_case_ids: list[str]
    source: Literal["recorded", "live"]
    status: JobState
    job_id: str | None
    dataset_match: bool
    price_profile: str | None = None


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY, request_id TEXT NOT NULL UNIQUE,
                    request_json TEXT NOT NULL, state TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS one_active_job ON jobs((1))
                    WHERE state IN ('queued', 'running');
                CREATE TABLE IF NOT EXISTS reviews (
                    run_id TEXT NOT NULL REFERENCES runs(run_id), case_id TEXT NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY (run_id, case_id)
                );
            """)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5, isolation_level="IMMEDIATE")
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _run(connection: sqlite3.Connection, run_id: str) -> StoredRun:
        row = connection.execute("SELECT payload FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            raise NotFound("Evaluation run was not found.")
        return StoredRun.model_validate_json(row["payload"])

    @staticmethod
    def _job(connection: sqlite3.Connection, job_id: str) -> Job:
        row = connection.execute("SELECT payload FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        if row is None:
            raise NotFound("Evaluation job was not found.")
        return Job.model_validate_json(row["payload"])

    @staticmethod
    def _save_run(connection: sqlite3.Connection, run: StoredRun) -> None:
        connection.execute(
            "UPDATE runs SET payload=? WHERE run_id=?",
            (run.model_dump_json(), run.report.run_id),
        )

    @staticmethod
    def _save_job(connection: sqlite3.Connection, job: Job) -> None:
        connection.execute(
            "UPDATE jobs SET state=?,payload=? WHERE job_id=?",
            (job.state, job.model_dump_json(), job.job_id),
        )

    def import_recorded(self, report: RunReport, dataset: Dataset, dataset_match: bool) -> None:
        with self.connection() as connection:
            if connection.execute("SELECT 1 FROM runs WHERE run_id=?", (report.run_id,)).fetchone():
                return
            stored = StoredRun(
                report=report,
                dataset=dataset,
                selected_case_ids=[row.case_id for row in report.results],
                source="recorded",
                status="completed",
                job_id=None,
                dataset_match=dataset_match,
                price_profile=PRICE_PROFILE
                if (
                    report.run_id in KNOWN_RECORDED_RUNS
                    and report.deployment == "case-prep-mini"
                    and all(
                        row.usage is None or row.usage.model == "case-prep-mini"
                        for row in report.results
                    )
                )
                else None,
            )
            connection.execute(
                "INSERT INTO runs(run_id,payload) VALUES(?,?)",
                (report.run_id, stored.model_dump_json()),
            )

    def get_run(self, run_id: str) -> StoredRun:
        with self.connection() as connection:
            return self._run(connection, run_id)

    def list_runs(self) -> list[StoredRun]:
        with self.connection() as connection:
            rows = connection.execute("SELECT payload FROM runs ORDER BY run_id DESC").fetchall()
            return [StoredRun.model_validate_json(row["payload"]) for row in rows]

    def reviews(self, run_id: str) -> list[Review]:
        with self.connection() as connection:
            self._run(connection, run_id)
            return [
                Review.model_validate_json(row["payload"])
                for row in connection.execute(
                    "SELECT payload FROM reviews WHERE run_id=? ORDER BY case_id", (run_id,)
                )
            ]

    def save_review(self, run_id: str, case_id: str, value: ReviewInput) -> Review:
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            run = self._run(connection, run_id)
            if not any(result.case_id == case_id for result in run.report.results):
                raise NotFound("A completed case result is required before review.")
            previous = connection.execute(
                "SELECT payload FROM reviews WHERE run_id=? AND case_id=?", (run_id, case_id)
            ).fetchone()
            revision = (
                1
                if previous is None
                else Review.model_validate_json(previous["payload"]).revision + 1
            )
            review = Review(
                **value.model_dump(),
                run_id=run_id,
                case_id=case_id,
                updated_at=now(),
                revision=revision,
                timing_method="not_recorded"
                if value.review_seconds is None
                else "browser_stopwatch_unverified",
            )
            connection.execute(
                "INSERT INTO reviews(run_id,case_id,payload) VALUES(?,?,?) "
                "ON CONFLICT(run_id,case_id) DO UPDATE SET payload=excluded.payload",
                (run_id, case_id, review.model_dump_json()),
            )
            return review

    def run_card(self, run: StoredRun) -> RunCard:
        report = run.report
        usages = [result.usage for result in report.results]
        has_usage = bool(usages) and all(
            value is not None and value.input_tokens is not None and value.output_tokens is not None
            for value in usages
        )
        input_tokens = (
            sum(value.input_tokens or 0 for value in usages if value) if has_usage else None
        )
        output_tokens = (
            sum(value.output_tokens or 0 for value in usages if value) if has_usage else None
        )
        cost = (
            round((input_tokens * 0.25 + output_tokens * 2) / 1_000_000, 8)
            if input_tokens is not None
            and output_tokens is not None
            and run.price_profile == PRICE_PROFILE
            else None
        )
        return RunCard(
            run_id=report.run_id,
            started_at=report.started_at,
            provider=report.provider,
            deployment=report.deployment,
            dataset_version=report.dataset_version,
            dataset_sha256=report.dataset_sha256,
            prompt_version=report.prompt_version,
            variant=report.variant,
            source=run.source,
            status=run.status,
            total_cases=len(run.selected_case_ids),
            attempted_count=max(len(report.results), self.get_job(run.job_id).started_cases)
            if run.job_id
            else len(report.results),
            automatic_pass_count=report.summary.cases_passing_all_automatic_checks,
            request_or_schema_failures=report.summary.request_or_schema_failures,
            review_count=len(self.reviews(report.run_id)),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=cost,
            job_id=run.job_id,
            price_profile=run.price_profile,
            estimate_note=ESTIMATE_NOTE if run.price_profile else None,
        )

    def create_job(
        self,
        request: JobInput,
        report: RunReport,
        dataset: Dataset,
        selected_case_ids: list[str],
        planning_estimate: float,
    ) -> tuple[Job, bool]:
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT request_json,payload FROM jobs WHERE request_id=?", (request.request_id,)
            ).fetchone()
            request_json = json.dumps(request.model_dump(), sort_keys=True)
            if existing:
                if existing["request_json"] != request_json:
                    raise Conflict("Request ID already belongs to a different run request.")
                return Job.model_validate_json(existing["payload"]), False
            if connection.execute(
                "SELECT 1 FROM jobs WHERE state IN ('queued','running')"
            ).fetchone():
                raise Conflict(
                    "Another evaluation is active. Wait or cancel it before starting one."
                )
            job = Job(
                job_id="job-" + uuid4().hex,
                run_id=report.run_id,
                request_id=request.request_id,
                state="queued",
                variant=request.variant,
                total_cases=len(selected_case_ids),
                completed_cases=0,
                max_output_tokens=request.max_output_tokens,
                planning_estimate_usd=planning_estimate,
                estimate_note=ESTIMATE_NOTE,
                created_at=now(),
                updated_at=now(),
                error=None,
            )
            stored = StoredRun(
                report=report,
                dataset=dataset,
                selected_case_ids=selected_case_ids,
                source="live",
                status="queued",
                job_id=job.job_id,
                dataset_match=True,
                price_profile=PRICE_PROFILE,
            )
            connection.execute(
                "INSERT INTO runs(run_id,payload) VALUES(?,?)",
                (report.run_id, stored.model_dump_json()),
            )
            connection.execute(
                "INSERT INTO jobs(job_id,request_id,request_json,state,payload) VALUES(?,?,?,?,?)",
                (job.job_id, job.request_id, request_json, job.state, job.model_dump_json()),
            )
            return job, True

    def get_job(self, job_id: str) -> Job:
        with self.connection() as connection:
            return self._job(connection, job_id)

    def job_for_request(self, request: JobInput) -> Job | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT request_json,payload FROM jobs WHERE request_id=?", (request.request_id,)
            ).fetchone()
            if row is None:
                return None
            if row["request_json"] != json.dumps(request.model_dump(), sort_keys=True):
                raise Conflict("Request ID already belongs to a different run request.")
            return Job.model_validate_json(row["payload"])

    def active_job(self) -> Job | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT payload FROM jobs WHERE state IN ('queued','running')"
            ).fetchone()
            return Job.model_validate_json(row["payload"]) if row else None

    def set_state(self, job_id: str, state: JobState, error: str | None = None) -> Job:
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            job = self._job(connection, job_id)
            if job.state not in ("queued", "running"):
                return job
            job.state, job.updated_at, job.error = state, now(), error
            run = self._run(connection, job.run_id)
            run.status = state
            self._save_run(connection, run)
            self._save_job(connection, job)
            return job

    def save_result(self, job_id: str, result: CaseResult) -> bool:
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            job = self._job(connection, job_id)
            if job.state != "running":
                return False
            run = self._run(connection, job.run_id)
            if result.case_id not in run.selected_case_ids or any(
                row.case_id == result.case_id for row in run.report.results
            ):
                raise Conflict("Case result is outside this run or already recorded.")
            run.report.results.append(result)
            run.report.summary = summarize(run.report.results)
            job.completed_cases = len(run.report.results)
            job.current_case_id = None
            job.updated_at = now()
            self._save_run(connection, run)
            self._save_job(connection, job)
            return True

    def start_case(self, job_id: str, case_id: str) -> bool:
        """Commit the attempt boundary before a possibly billable external request."""
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            job = self._job(connection, job_id)
            if job.state != "running":
                return False
            run = self._run(connection, job.run_id)
            if (
                job.current_case_id is not None
                or case_id not in run.selected_case_ids
                or any(row.case_id == case_id for row in run.report.results)
            ):
                raise Conflict("Case attempt is already active, completed, or outside this run.")
            job.started_cases += 1
            job.current_case_id = case_id
            job.updated_at = now()
            self._save_job(connection, job)
            return True

    def interrupt_active(self) -> None:
        job = self.active_job()
        if job:
            self.set_state(
                job.job_id,
                "interrupted",
                "Service stopped before completion. No requests replayed; cost may be partial.",
            )
