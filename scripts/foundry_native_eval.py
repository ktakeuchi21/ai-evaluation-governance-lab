"""Prepare, explicitly submit, and separately read a two-row native groundedness evaluation."""

import argparse
import fcntl
import json
import os
import re
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal, Protocol
from urllib.parse import urlsplit
from uuid import uuid4

from pydantic import Field, ValidationError

from evaluation.case_prep import PROMPT_VERSION, Record, digest
from scripts.export_foundry_eval import (
    EXPORT_VERSION,
    MAX_REPORT_BYTES,
    SUMMARY_QUERY,
    ExportManifest,
    ExportRow,
    Snapshot,
    local_path,
    snapshot_from_prompt,
)

EVALUATOR_NAME: Final = "builtin.groundedness"
EVALUATOR_VERSION: Final = "18"
TERMINAL = {"completed", "failed", "canceled"}
SAFE_ID = re.compile(r"[A-Za-z0-9_.:-]{1,200}")


class NativeError(ValueError):
    """A message that is safe to display without remote payloads or credentials."""


class CostBasis(Record):
    assumed_model: str = "gpt-5-mini, 2025-08-07, Global Standard"
    assumed_input_usd_per_million: float = 0.25
    assumed_output_usd_per_million: float = 2.0
    conservative_input_tokens_per_invocation: int = 400_000
    maximum_output_tokens_per_invocation: int = 128_000
    assumed_invocations_per_row: int = 1
    conditional_model_cost_usd: float = 0.712
    verified_spend_cap_usd: None = None
    evaluator_output_cap: None = None
    server_retry_policy: Literal["not_exposed"] = "not_exposed"
    server_invocations_per_row: Literal["not_verified"] = "not_verified"
    pricing_url: str = "https://azure.microsoft.com/en-us/pricing/details/foundryobservability/"
    limitations: list[str] = Field(
        default_factory=lambda: [
            "The deployment-to-model mapping and prices must be verified before submission.",
            "$0.712 assumes exactly one judge invocation per row; it is not a spend cap.",
            "400k input plus 128k output is deliberately conservative about the context window.",
            "Evaluator v18 exposes no output cap, invocation count, or server retry control.",
            "Client retries are disabled; that does not disable service-side evaluator retries.",
            "AI-assisted evaluation pricing is token based; NLP compute is a separate category.",
            "No NLP evaluator, storage upload, tracing, or logging resource is requested here.",
            "Run usage/cost fields may exclude evaluator usage and evaluation runtime charges.",
            "This runner cannot enforce an Azure billing limit or verify all service charges.",
        ]
    )


class NativeState(Record):
    format_version: Literal["foundry-native-groundedness-v1"] = "foundry-native-groundedness-v1"
    operation_id: str = Field(pattern=r"^native-[a-f0-9]{24}$")
    created_at: str
    updated_at: str
    stage: Literal["prepared", "eval_pending", "eval_created", "run_pending", "run_created"]
    judge_deployment: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
    evaluator_name: Literal["builtin.groundedness"] = EVALUATOR_NAME
    evaluator_version: Literal["18"] = EVALUATOR_VERSION
    source_export_sha256: str
    source_manifest: ExportManifest
    selected_rows: list[ExportRow] = Field(min_length=2, max_length=2)
    selection: str = "Both prompt variants for one deliberately selected boundary case."
    cost_basis: CostBasis = Field(default_factory=CostBasis)
    uncapped_cost_acknowledged: bool = False
    project_endpoint_sha256: str | None = None
    eval_id: str | None = None
    run_id: str | None = None
    report_url: str | None = None
    last_error_code: str | None = None
    last_snapshot: dict[str, Any] | None = None
    limitations: list[str] = Field(
        default_factory=lambda: [
            "Two selected rows are a boundary-case demonstration, not a representative estimate.",
            "Groundedness is an AI judgment about the saved summary, not a human review label.",
            "The task query is summary-only; original prompts/hashes remain in local provenance.",
            "No new case-preparation output is generated; exact recorded summaries are evaluated.",
            "Ground truth is not sent to the groundedness evaluator.",
            "Failed source requests remain in the source manifest, outside the native denominator.",
            "Pending submissions are never automatically retried or recreated after uncertainty.",
        ]
    )


def now() -> str:
    return datetime.now(UTC).isoformat()


def validate_rows(rows: list[ExportRow]) -> None:
    if len(rows) != 2 or {row.variant for row in rows} != {"baseline", "grounded"}:
        raise NativeError("Select exactly one baseline and one grounded row.")
    if len({row.item_id for row in rows}) != 2 or len({row.case_id for row in rows}) != 1:
        raise NativeError("The selected rows must be distinct outputs for the same case.")
    if len({(row.dataset_version, row.dataset_sha256, row.context) for row in rows}) != 1:
        raise NativeError("Both variants must use the same dataset and source snapshot.")
    for row in rows:
        snapshot = snapshot_from_prompt(row.original_prompt, row.prompt_sha256, row.variant)
        if (
            Snapshot.model_validate_json(row.context) != snapshot
            or row.prompt_version != PROMPT_VERSION
            or row.response_sha256 != digest(row.response)
            or not row.response.strip()
            or row.query != SUMMARY_QUERY + f" Requested patient: {snapshot.case.patient_id}."
        ):
            raise NativeError("An exported row does not match its recorded prompt/response hashes.")


def prepare(data: Path, case_id: str, deployment: str) -> NativeState:
    if data.stat().st_size > MAX_REPORT_BYTES:
        raise NativeError("The local JSONL input exceeds 25 MiB.")
    content = data.read_bytes()
    manifest = ExportManifest.model_validate_json(data.with_suffix(".manifest.json").read_bytes())
    rows = [ExportRow.model_validate_json(line) for line in content.splitlines() if line.strip()]
    if (
        manifest.export_version != EXPORT_VERSION
        or manifest.data_sha256 != digest(content)
        or manifest.exported_cases != len(rows)
        or manifest.attempted_cases != len(rows) + len(manifest.omitted_cases)
        or len({row.item_id for row in rows}) != len(rows)
    ):
        raise NativeError("The export and manifest hashes or counts do not agree.")
    selected = sorted((row for row in rows if row.case_id == case_id), key=lambda row: row.variant)
    validate_rows(selected)
    timestamp = now()
    return NativeState(
        operation_id="native-" + uuid4().hex[:24],
        created_at=timestamp,
        updated_at=timestamp,
        stage="prepared",
        judge_deployment=deployment,
        source_export_sha256=digest(content),
        source_manifest=manifest,
        selected_rows=selected,
    )


def save_state(path: Path, state: NativeState, *, new: bool = False) -> None:
    """Publish a durable receipt atomically; preparation never overwrites another receipt."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise NativeError("A state receipt must be a regular local file.")
    state.updated_at = now()
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(state.model_dump_json(indent=2) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        if new:
            os.link(temporary, path)
        else:
            os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@contextmanager
def locked_state(path: Path) -> Iterator[NativeState]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_REPORT_BYTES:
        raise NativeError("Use an existing regular state receipt of at most 25 MiB.")
    with path.with_suffix(path.suffix + ".lock").open("a") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise NativeError("Another operation currently holds this receipt lock.") from None
        try:
            state = NativeState.model_validate_json(path.read_bytes())
            validate_rows(state.selected_rows)
            yield state
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def safe_id(value: Any) -> str:
    if not isinstance(value, str) or not SAFE_ID.fullmatch(value):
        raise NativeError("The service returned an unsupported identifier.")
    return value


def safe_url(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or not parsed.hostname
        or any(key in parsed.query.lower() for key in ("sig=", "token=", "key="))
    ):
        return None
    return value


def safe_error(error: Exception) -> str:
    status = getattr(error, "status_code", None)
    return f"http_{status}" if isinstance(status, int) and 100 <= status <= 599 else "request_error"


class Gateway(Protocol):
    def create_eval(self, state: NativeState) -> dict[str, Any]: ...
    def create_run(self, state: NativeState) -> dict[str, Any]: ...
    def read_run(self, state: NativeState) -> dict[str, Any]: ...


def submit(path: Path, state: NativeState, gateway: Gateway) -> None:
    if state.stage not in {"prepared", "eval_created"}:
        raise NativeError(
            "This receipt already records a run or an uncertain submission. "
            "Read/recover the known operation; do not recreate it."
        )
    if not state.uncapped_cost_acknowledged:
        raise NativeError("Submission requires explicit acknowledgment of the uncapped judge cost.")
    try:
        if state.stage == "prepared":
            state.stage = "eval_pending"
            save_state(path, state)
            created_eval = gateway.create_eval(state)
            state.eval_id = safe_id(created_eval.get("id"))
            state.stage = "eval_created"
            save_state(path, state)
        if state.eval_id is None:
            raise NativeError("An existing evaluation receipt is missing its evaluation ID.")
        state.stage = "run_pending"
        save_state(path, state)
        created_run = gateway.create_run(state)
        state.run_id = safe_id(created_run.get("id"))
        state.report_url = safe_url(created_run.get("report_url"))
        state.stage = "run_created"
        state.last_error_code = None
        save_state(path, state)
    except Exception as error:
        state.last_error_code = safe_error(error)
        save_state(path, state)
        raise NativeError(
            f"Submission stopped ({state.last_error_code}); the receipt preserves known IDs. "
            "The outcome may be uncertain. No automatic retry was made."
        ) from None


def read_once(path: Path, state: NativeState, gateway: Gateway) -> None:
    if state.eval_id is None or state.run_id is None:
        raise NativeError("A read needs both known eval_id and run_id in the receipt.")
    try:
        snapshot = gateway.read_run(state)
        if snapshot.get("eval_id") != state.eval_id or snapshot.get("run_id") != state.run_id:
            raise NativeError("The retrieved run does not match the receipt IDs.")
        if snapshot.get("operation_id") != state.operation_id:
            raise NativeError("The retrieved run does not match the receipt operation metadata.")
        state.last_snapshot = snapshot
        state.report_url = safe_url(snapshot.get("report_url")) or state.report_url
        state.last_error_code = None
        save_state(path, state)
    except Exception as error:
        state.last_error_code = safe_error(error)
        save_state(path, state)
        raise NativeError(
            f"Read failed ({state.last_error_code}); retrying a read is safe."
        ) from None


def cloud_item(row: ExportRow) -> dict[str, object]:
    """Only source context and actual response are evaluator inputs; no authored expected labels."""
    return {
        key: getattr(row, key)
        for key in (
            "item_id",
            "run_id",
            "case_id",
            "variant",
            "query",
            "response",
            "context",
            "dataset_version",
            "dataset_sha256",
            "prompt_version",
            "prompt_sha256",
            "response_sha256",
            "source_report_sha256",
            "evaluation_scope",
            "query_origin",
        )
    }


@contextmanager
def azure_gateway(env_file: Path, state: NativeState) -> Iterator[Gateway]:
    """Only submit/read enter this context; offline preparation never creates a cloud client."""
    from ai_gateway.foundry import FoundrySettings
    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import TestingCriterionAzureAIEvaluator
    from azure.identity import AzureCliCredential
    from openai.types.eval_create_params import DataSourceConfigCustom
    from openai.types.evals.create_eval_jsonl_run_data_source_param import (
        CreateEvalJSONLRunDataSourceParam,
        SourceFileContent,
        SourceFileContentContent,
    )

    settings = FoundrySettings(_env_file=env_file)
    endpoint_hash = digest(settings.project_endpoint)
    if state.project_endpoint_sha256 not in (None, endpoint_hash):
        raise NativeError("The configured Azure project differs from this receipt's project.")
    state.project_endpoint_sha256 = endpoint_hash
    with (
        AzureCliCredential(process_timeout=10) as credential,
        AIProjectClient(
            endpoint=settings.project_endpoint,
            credential=credential,
            retry_total=0,
            logging_enable=False,
            connection_timeout=15,
            read_timeout=45,
        ) as project,
        project.get_openai_client(max_retries=0, timeout=45) as client,
    ):

        class SDKGateway:
            def create_eval(self, current: NativeState) -> dict[str, Any]:
                criterion = TestingCriterionAzureAIEvaluator(
                    type="azure_ai_evaluator",
                    name="groundedness",
                    evaluator_name=current.evaluator_name,
                    evaluator_version=current.evaluator_version,
                    initialization_parameters={"deployment_name": current.judge_deployment},
                    data_mapping={
                        key: "{{item." + key + "}}" for key in ("query", "response", "context")
                    },
                )
                result = client.evals.create(
                    name=current.operation_id,
                    data_source_config=DataSourceConfigCustom(
                        type="custom",
                        item_schema={
                            "type": "object",
                            "properties": {
                                key: {"type": "string"} for key in ("query", "response", "context")
                            },
                            "required": ["query", "response", "context"],
                        },
                    ),
                    testing_criteria=[criterion],
                    metadata={"operation_id": current.operation_id, "scope": "summary_only"},
                )
                return {"id": result.id}

            def create_run(self, current: NativeState) -> dict[str, Any]:
                assert current.eval_id is not None
                source = CreateEvalJSONLRunDataSourceParam(
                    type="jsonl",
                    source=SourceFileContent(
                        type="file_content",
                        content=[
                            SourceFileContentContent(item=cloud_item(row))
                            for row in current.selected_rows
                        ],
                    ),
                )
                result = client.evals.runs.create(
                    eval_id=current.eval_id,
                    name=current.operation_id,
                    data_source=source,
                    metadata={"operation_id": current.operation_id, "scope": "summary_only"},
                )
                return {"id": result.id, "report_url": result.report_url}

            def read_run(self, current: NativeState) -> dict[str, Any]:
                assert current.eval_id is not None and current.run_id is not None
                result = client.evals.runs.retrieve(run_id=current.run_id, eval_id=current.eval_id)
                snapshot: dict[str, Any] = {
                    "read_at": now(),
                    "eval_id": result.eval_id,
                    "run_id": result.id,
                    "operation_id": (result.metadata or {}).get("operation_id"),
                    "status": safe_id(result.status),
                    "report_url": safe_url(result.report_url),
                    "result_counts": result.result_counts.model_dump(mode="json"),
                    "criteria_counts": [
                        item.model_dump(mode="json") for item in result.per_testing_criteria_results
                    ],
                    "service_reported_usage": [
                        item.model_dump(mode="json") for item in result.per_model_usage
                    ],
                    "usage_scope": "Service fields may exclude judge usage and runtime charges.",
                    "actual_cost_usd": None,
                    "output_items": [],
                }
                if result.status in TERMINAL:
                    items = client.evals.runs.output_items.list(
                        run_id=current.run_id, eval_id=current.eval_id, limit=10
                    )
                    for index, item in enumerate(items):
                        if index >= len(current.selected_rows):
                            raise NativeError(
                                "The service returned more output rows than submitted."
                            )
                        snapshot["output_items"].append(
                            {
                                "id": safe_id(item.id),
                                "datasource_item_id": item.datasource_item_id,
                                "item_id": item.datasource_item.get("item_id"),
                                "status": safe_id(item.status),
                                "results": [
                                    {
                                        "name": grade.name,
                                        "passed": grade.passed,
                                        "score": grade.score,
                                        "reason": grade.model_dump().get("reason"),
                                    }
                                    for grade in item.results
                                ],
                            }
                        )
                return snapshot

        yield SDKGateway()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    preparing = subparsers.add_parser("prepare", help="Validate and save a plan offline.")
    preparing.add_argument("--data", type=local_path, required=True)
    preparing.add_argument("--state", type=local_path, required=True)
    preparing.add_argument(
        "--case-id", default="case-prep-18", choices=["case-prep-18", "case-prep-19"]
    )
    preparing.add_argument("--judge-deployment", default="case-prep-mini")
    for command in ("submit", "read"):
        remote = subparsers.add_parser(command)
        remote.add_argument("--state", type=local_path, required=True)
        remote.add_argument("--env-file", type=local_path, default=Path(".env.foundry"))
        if command == "submit":
            remote.add_argument("--live", action="store_true")
            remote.add_argument("--accept-uncapped-judge-cost", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            state = prepare(args.data, args.case_id, args.judge_deployment)
            save_state(args.state, state, new=True)
        else:
            if args.command == "submit" and not (args.live and args.accept_uncapped_judge_cost):
                raise NativeError("submit requires --live and --accept-uncapped-judge-cost.")
            with locked_state(args.state) as state:
                if args.command == "submit":
                    state.uncapped_cost_acknowledged = True
                with azure_gateway(args.env_file, state) as gateway:
                    if args.command == "submit":
                        submit(args.state, state, gateway)
                    else:
                        read_once(args.state, state, gateway)
        print(
            json.dumps(
                {
                    "state": str(args.state.resolve()),
                    "stage": state.stage,
                    "operation_id": state.operation_id,
                    "selected_rows": len(state.selected_rows),
                    "eval_id": state.eval_id,
                    "run_id": state.run_id,
                    "report_url": state.report_url,
                    "status": state.last_snapshot.get("status") if state.last_snapshot else None,
                    "conditional_model_cost_usd": state.cost_basis.conditional_model_cost_usd,
                    "verified_spend_cap_usd": None,
                },
                indent=2,
            )
        )
        return 0
    except NativeError as error:
        print(str(error), file=sys.stderr)
    except (ValidationError, ValueError, OSError):
        print("Local validation or file operation failed; no raw data was logged.", file=sys.stderr)
    except Exception:
        print("Azure client setup failed; no raw exception was logged.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
