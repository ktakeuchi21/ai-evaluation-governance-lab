"""Isolated localhost evaluation API. Run with one uvicorn worker on 127.0.0.1:8005."""

import asyncio
import fcntl
import ipaddress
import json
import math
import os
import re
import sqlite3
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from ai_gateway.foundry import FoundryProvider, FoundrySettings
from ai_gateway.provider import AIProvider, AISettings
from fastapi import FastAPI, HTTPException, Request
from fastapi import Path as PathParameter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from evaluation.api_models import (
    CaseDetail,
    Configuration,
    DatasetConfiguration,
    DatasetDetail,
    Job,
    JobInput,
    Limits,
    Pricing,
    PromptConfiguration,
    ProviderConfiguration,
    Review,
    ReviewInput,
    Reviews,
    RunDetail,
    RunList,
    SnapshotCase,
)
from evaluation.case_prep import (
    CHECK_NAMES,
    LIMITATIONS,
    PROMPT_VERSION,
    ROOT,
    CasePreparation,
    Dataset,
    build_prompt,
    digest,
    evidence_sources,
    load_dataset,
    score,
)
from evaluation.storage import (
    ESTIMATE_NOTE,
    PRICE_PROFILE,
    PRICE_SOURCE,
    Conflict,
    NotFound,
    Store,
)
from scripts.foundry_demo import (
    RunReport,
    RunSummary,
    configuration_status,
    run_evaluation,
    summarize,
)

RUN_PATTERN = r"^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}$"
RunID = Annotated[str, PathParameter(pattern=RUN_PATTERN)]
CaseID = Annotated[str, PathParameter(pattern=r"^case-prep-[0-9]{2}$")]
JobID = Annotated[str, PathParameter(pattern=r"^job-[0-9a-f]{32}$")]
DATASETS = {
    "case-prep-v1": ROOT / "evaluation/datasets/case-prep-v1.json",
    "case-prep-holdout-v1": ROOT / "evaluation/datasets/case-prep-holdout-v1.json",
}
MAX_BODY_BYTES = 32768


class LocalBoundary:
    """Reject DNS rebinding, cross-origin mutation, non-loopback callers, and large bodies."""

    def __init__(self, app: ASGIApp, port: int = 8005) -> None:
        self.app = app
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers: dict[str, list[str]] = {}
        for name, value in scope.get("headers", []):
            headers.setdefault(name.decode("latin1").lower(), []).append(value.decode("latin1"))
        host_values = headers.get("host", [])
        host = host_values[0] if len(host_values) == 1 else ""
        try:
            peer = scope.get("client")
            local = bool(peer and ipaddress.ip_address(peer[0]).is_loopback)
        except ValueError:
            local = False
        status, detail = 0, ""
        if host not in self.hosts or not local:
            status, detail = 403, "This evaluation API accepts loopback requests only."
        origins = headers.get("origin", [])
        if origins and origins != ["http://" + host]:
            status, detail = 403, "Cross-origin evaluation requests are not allowed."
        write = scope["method"] not in {"GET", "HEAD", "OPTIONS"}
        if write and (origins != ["http://" + host] or headers.get("x-evaluation-local") != ["1"]):
            status, detail = 403, "A trusted local request header and matching origin are required."
        if write and headers.get("content-type", [""])[0].split(";", 1)[0] != "application/json":
            status, detail = 415, "Evaluation writes require application/json."
        if status:
            await JSONResponse(status_code=status, content={"detail": detail})(scope, receive, send)
            return
        content = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            content.extend(message.get("body", b""))
            if len(content) > MAX_BODY_BYTES:
                await JSONResponse(
                    status_code=413, content={"detail": "Evaluation request body is too large."}
                )(scope, receive, send)
                return
            if not message.get("more_body", False):
                break
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(content), "more_body": False}

        await self.app(scope, replay, send)


def available_datasets() -> dict[str, tuple[Dataset, str]]:
    return {name: load_dataset(path) for name, path in DATASETS.items() if path.is_file()}


def provider_configuration(live_enabled: bool, price_profile: str) -> ProviderConfiguration:
    settings = AISettings()
    status = configuration_status(settings)
    detail, ready = str(status["detail"]), bool(status["ready_to_attempt"])
    if not live_enabled:
        ready, detail = False, "Recorded review mode. Enable live runs in the local server setup."
    elif price_profile != PRICE_PROFILE or settings.model != "case-prep-mini":
        ready, detail = (
            False,
            "The verified local GPT-5-mini deployment and price profile are required.",
        )
    return ProviderConfiguration(
        deployment=settings.model,
        ready_to_attempt=ready,
        detail=detail,
    )


def planning_estimate(dataset: Dataset, request: JobInput) -> float:
    # Bytes overestimate prompt tokens for this authored dataset. Include the output schema
    # and an additional 4096-token allowance for request framing. This is not a billing cap.
    schema_bytes = len(json.dumps(CasePreparation.model_json_schema()).encode())
    input_allowance = sum(
        len(build_prompt(row.input, request.variant).encode()) + schema_bytes + 4096
        for row in dataset.examples[: request.limit]
    )
    estimate = (input_allowance * 0.25 + request.limit * request.max_output_tokens * 2) / 1_000_000
    return math.ceil(estimate * 100) / 100


def _live_provider(output_tokens: int) -> AIProvider:
    settings = FoundrySettings().model_copy(update={"max_output_tokens": output_tokens})
    return FoundryProvider(model=AISettings().model, settings=settings)


def _import_reports(store: Store, roots: tuple[Path, ...]) -> None:
    datasets = available_datasets()
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*.json")):
            if path.is_symlink() or path.stat().st_size > 2_000_000:
                continue
            try:
                report = RunReport.model_validate_json(path.read_bytes())
                if not re.fullmatch(RUN_PATTERN, report.run_id):
                    continue
                current = datasets.get(report.dataset_version)
                if current is None:
                    continue
                dataset, sha256 = current
                if sha256 != report.dataset_sha256:
                    continue
                by_id = {row.case_id: row for row in dataset.examples}
                if (
                    not report.results
                    or len(report.results) > 24
                    or len({row.case_id for row in report.results}) != len(report.results)
                ):
                    continue
                if any(
                    row.case_id not in by_id
                    or row.prompt != build_prompt(by_id[row.case_id].input, report.variant)
                    or row.prompt_sha256 != digest(row.prompt)
                    or row.checks != score(by_id[row.case_id], row.output)
                    or (row.output is None) == (row.error is None)
                    or row.latency_seconds < 0
                    or (
                        row.usage is not None
                        and any(
                            count is not None and count < 0
                            for count in (
                                row.usage.input_tokens,
                                row.usage.output_tokens,
                                row.usage.total_tokens,
                            )
                        )
                    )
                    for row in report.results
                ):
                    continue
                if report.summary != summarize(report.results):
                    continue
                store.import_recorded(report, dataset, dataset_match=True)
            except (OSError, ValueError, ValidationError):
                # Unrecognized files are not trusted as evaluation evidence.
                continue


def create_app(
    *,
    database_path: Path | None = None,
    recorded_roots: tuple[Path, ...] | None = None,
    live_enabled: bool | None = None,
    price_profile: str | None = None,
    provider_factory: Callable[[int], AIProvider] = _live_provider,
    port: int = 8005,
) -> FastAPI:
    db_path = database_path or ROOT / "output/evaluation/evaluation.sqlite3"
    roots = (
        recorded_roots
        if recorded_roots is not None
        else (
            ROOT / "output/foundry",
            ROOT / "evaluation/recorded",
        )
    )
    enabled = (
        live_enabled if live_enabled is not None else os.getenv("EVALUATION_ENABLE_LIVE") == "1"
    )
    profile = (
        price_profile if price_profile is not None else os.getenv("EVALUATION_PRICE_PROFILE", "")
    )
    tasks: dict[str, asyncio.Task[None]] = {}
    store: Store

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        nonlocal store
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with db_path.with_suffix(".lock").open("a+") as lock:
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("The local evaluation service is already running.") from None
            store = Store(db_path)
            application.state.store = store
            store.interrupt_active()
            _import_reports(store, roots)
            try:
                yield
            finally:
                store.interrupt_active()
                for task in tasks.values():
                    task.cancel()
                await asyncio.gather(*tasks.values(), return_exceptions=True)
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    app = FastAPI(title="Local Evaluation Workbench", version="0.1.0", lifespan=lifespan)
    app.add_middleware(LocalBoundary, port=port)

    @app.exception_handler(NotFound)
    async def missing(request: Request, error: NotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @app.exception_handler(Conflict)
    async def conflict(request: Request, error: Conflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @app.exception_handler(sqlite3.Error)
    async def database_failure(request: Request, error: sqlite3.Error) -> JSONResponse:
        return JSONResponse(
            status_code=503, content={"detail": "Local evaluation storage unavailable."}
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422, content={"detail": "Invalid evaluation request fields."}
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"service": "evaluation", "status": "ok", "mode": "local"}

    @app.get("/config", response_model=Configuration)
    async def config() -> Configuration:
        datasets = available_datasets()
        metadata = [
            DatasetConfiguration(version=name, sha256=sha, case_count=len(dataset.examples))
            for name, (dataset, sha) in datasets.items()
        ]
        return Configuration(
            dataset=metadata[0],
            datasets=metadata,
            prompts=[
                PromptConfiguration(variant="baseline", version=PROMPT_VERSION, label="Baseline"),
                PromptConfiguration(
                    variant="grounded", version=PROMPT_VERSION, label="Grounded checklist"
                ),
            ],
            provider=provider_configuration(enabled, profile),
            limits=Limits(),
            pricing=Pricing(
                profile=PRICE_PROFILE, source_url=PRICE_SOURCE, estimate_note=ESTIMATE_NOTE
            ),
            active_job=store.active_job(),
            limitations=LIMITATIONS,
        )

    @app.get("/datasets/{version}", response_model=DatasetDetail)
    async def dataset_detail(version: str) -> DatasetDetail:
        selected = available_datasets().get(version)
        if selected is None:
            raise NotFound("This authored dataset version is not available.")
        dataset, sha256 = selected
        return DatasetDetail(dataset=dataset, sha256=sha256)

    @app.get("/runs", response_model=RunList)
    async def runs() -> RunList:
        return RunList(runs=[store.run_card(run) for run in store.list_runs()])

    @app.get("/runs/{run_id}", response_model=RunDetail)
    async def run_detail(run_id: RunID) -> RunDetail:
        run = store.get_run(run_id)
        return RunDetail(
            run=store.run_card(run),
            report=run.report,
            reviews=store.reviews(run_id),
            dataset_match=run.dataset_match,
            snapshot_cases=[
                SnapshotCase(case_id=row.case_id, scenario=row.scenario, expected=row.expected)
                for row in run.dataset.examples
                if row.case_id in run.selected_case_ids
            ],
        )

    @app.get("/runs/{run_id}/cases/{case_id}", response_model=CaseDetail)
    async def case_detail(run_id: RunID, case_id: CaseID) -> CaseDetail:
        run = store.get_run(run_id)
        if case_id not in run.selected_case_ids:
            raise NotFound("Case is not part of this evaluation run.")
        example = next(row for row in run.dataset.examples if row.case_id == case_id)
        return CaseDetail(
            run_id=run_id,
            case_id=case_id,
            scenario=example.scenario,
            input=example.input,
            expected=example.expected,
            evidence_sources=evidence_sources(example.input),
            result=next((row for row in run.report.results if row.case_id == case_id), None),
            review=next((row for row in store.reviews(run_id) if row.case_id == case_id), None),
        )

    @app.get("/runs/{run_id}/reviews", response_model=Reviews)
    async def reviews(run_id: RunID) -> Reviews:
        return Reviews(reviews=store.reviews(run_id))

    @app.put("/runs/{run_id}/cases/{case_id}/review", response_model=Review)
    async def save_review(run_id: RunID, case_id: CaseID, value: ReviewInput) -> Review:
        return store.save_review(run_id, case_id, value)

    async def execute(job: Job) -> None:
        try:
            active = store.set_state(job.job_id, "running")
            if active.state != "running":
                return
            run = store.get_run(job.run_id)
            provider = provider_factory(job.max_output_tokens)
            for example in run.dataset.examples:
                if example.case_id not in run.selected_case_ids:
                    continue
                if store.get_job(job.job_id).state != "running":
                    return
                if not store.start_case(job.job_id, example.case_id):
                    return
                partial = await run_evaluation(
                    provider=provider,
                    dataset=run.dataset,
                    dataset_sha256=run.report.dataset_sha256,
                    examples=[example],
                    variant=job.variant,
                    deployment=run.report.deployment,
                    run_id=job.run_id,
                )
                result = partial.results[0]
                if not store.save_result(job.job_id, result):
                    return
                if result.error and result.error.code in {
                    "authentication",
                    "permission",
                    "not_found",
                    "rate_limit",
                    "configuration",
                    "connection",
                    "timeout",
                    "request_rejected",
                    "provider_error",
                    "service_error",
                }:
                    store.set_state(job.job_id, "failed", result.error.detail)
                    return
            store.set_state(job.job_id, "completed")
        except asyncio.CancelledError:
            # State was persisted before cancellation or service shutdown. Never replay requests.
            raise
        except Exception:
            store.set_state(
                job.job_id, "failed", "Evaluation stopped unexpectedly. Raw error details withheld."
            )

    @app.post("/jobs", response_model=Job, status_code=202)
    async def start_job(value: JobInput) -> Job:
        existing = store.job_for_request(value)
        if existing is not None:
            return existing
        if any(not task.done() for task in tasks.values()):
            raise Conflict("Another evaluation is running or finishing cancellation.")
        readiness = provider_configuration(enabled, profile)
        if not readiness.ready_to_attempt:
            raise HTTPException(status_code=409, detail=readiness.detail)
        selected = available_datasets().get(value.dataset_version)
        if selected is None:
            raise NotFound("The selected authored dataset is not available.")
        dataset, sha256 = selected
        if value.limit > len(dataset.examples):
            raise HTTPException(
                status_code=422, detail="Requested count exceeds the selected dataset."
            )
        report = RunReport(
            run_id=datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:12],
            started_at=datetime.now(UTC).isoformat(),
            deployment=readiness.deployment,
            dataset_version=dataset.version,
            dataset_sha256=sha256,
            variant=value.variant,
            results=[],
            summary=RunSummary(
                attempted_cases=0,
                valid_outputs=0,
                request_or_schema_failures=0,
                cases_passing_all_automatic_checks=0,
                all_automatic_checks_pass_rate=0,
                per_check_pass_rates=dict.fromkeys(CHECK_NAMES, 0.0),
            ),
            limitations=LIMITATIONS,
        )
        job, created = store.create_job(
            value,
            report,
            dataset,
            [row.case_id for row in dataset.examples[: value.limit]],
            planning_estimate(dataset, value),
        )
        if created:
            task = asyncio.create_task(execute(job), name=job.job_id)
            tasks[job.job_id] = task
            task.add_done_callback(lambda _: tasks.pop(job.job_id, None))
        return job

    @app.get("/jobs/{job_id}", response_model=Job)
    async def job_detail(job_id: JobID) -> Job:
        return store.get_job(job_id)

    @app.post("/jobs/{job_id}/cancel", response_model=Job)
    async def cancel_job(job_id: JobID) -> Job:
        job = store.set_state(
            job_id,
            "cancelled",
            "Cancelled locally. An in-flight Azure request may incur cost; it will not replay.",
        )
        task = tasks.get(job_id)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        return job

    return app


app = create_app()
