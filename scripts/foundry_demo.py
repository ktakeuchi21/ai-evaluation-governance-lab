"""Validate the case-preparation pilot offline; --live explicitly enables bounded Azure calls."""

import argparse
import asyncio
import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import uuid4

from ai_gateway.foundry import FoundryError, FoundryProvider, FoundrySettings
from ai_gateway.provider import AIProvider, AISettings, GenerationMetadata, create_provider
from pydantic import ValidationError

from evaluation.case_prep import (
    CHECK_NAMES,
    DATASET_PATH,
    LIMITATIONS,
    MAX_CASES,
    PROMPT_VERSION,
    ROOT,
    CasePreparation,
    Dataset,
    Example,
    Record,
    Variant,
    build_prompt,
    digest,
    load_dataset,
    score,
)


class DemoError(ValueError):
    pass


class CaseError(Record):
    code: str
    detail: str


class CaseResult(Record):
    case_id: str
    prompt: str
    prompt_sha256: str
    output: CasePreparation | None
    error: CaseError | None
    latency_seconds: float
    usage: GenerationMetadata | None
    estimated_cost_usd: None = None
    checks: dict[str, bool]
    summary_factual_accuracy: Literal["unassessed"] = "unassessed"
    evidence_claim_support: Literal["unassessed"] = "unassessed"


class RunSummary(Record):
    attempted_cases: int
    valid_outputs: int
    request_or_schema_failures: int
    cases_passing_all_automatic_checks: int
    all_automatic_checks_pass_rate: float
    per_check_pass_rates: dict[str, float]


class RunReport(Record):
    run_id: str
    started_at: str
    provider: Literal["azure_foundry"] = "azure_foundry"
    deployment: str
    dataset_version: str
    dataset_sha256: str
    prompt_version: str = PROMPT_VERSION
    variant: Variant
    results: list[CaseResult]
    summary: RunSummary
    limitations: list[str]
    estimated_cost_usd: None = None


def select_examples(dataset: Dataset, limit: int, case_id: str | None = None) -> list[Example]:
    if not 1 <= limit <= MAX_CASES:
        raise DemoError(f"--limit must be between 1 and {MAX_CASES}.")
    selected = [row for row in dataset.examples if case_id is None or row.case_id == case_id]
    if not selected:
        raise DemoError("The requested case ID does not exist in this dataset.")
    return selected[:limit]


def summarize(results: list[CaseResult]) -> RunSummary:
    if not results:
        raise DemoError("A report requires at least one attempted case.")
    passed = sum(all(result.checks.values()) for result in results)
    return RunSummary(
        attempted_cases=len(results),
        valid_outputs=sum(result.output is not None for result in results),
        request_or_schema_failures=sum(result.error is not None for result in results),
        cases_passing_all_automatic_checks=passed,
        all_automatic_checks_pass_rate=passed / len(results),
        per_check_pass_rates={
            key: sum(result.checks[key] for result in results) / len(results) for key in CHECK_NAMES
        },
    )


async def run_evaluation(
    provider: AIProvider,
    dataset: Dataset,
    dataset_sha256: str,
    examples: list[Example],
    variant: Variant,
    deployment: str,
    run_id: str,
) -> RunReport:
    if not 1 <= len(examples) <= MAX_CASES:
        raise DemoError(f"A run must select between 1 and {MAX_CASES} cases.")
    started_at = datetime.now(UTC).isoformat()
    results: list[CaseResult] = []
    for case_number, example in enumerate(examples, start=1):
        prompt = build_prompt(example.input, variant)
        output: CasePreparation | None = None
        error: CaseError | None = None
        provider.last_metadata = None
        started = perf_counter()
        try:
            candidate = await provider.generate_structured(prompt, CasePreparation)
            # Revalidate at the evaluation boundary; do not trust custom provider implementations.
            output = CasePreparation.model_validate(candidate.model_dump())
        except FoundryError as failure:
            error = CaseError(code=failure.code, detail=failure.detail)
        except ValidationError:
            error = CaseError(code="invalid_response", detail="Output failed the required schema.")
        except Exception:
            error = CaseError(
                code="unexpected_provider_error",
                detail="Provider failed. Raw error text was withheld; check local configuration.",
            )
        results.append(
            CaseResult(
                case_id=example.case_id,
                prompt=prompt,
                prompt_sha256=digest(prompt),
                output=output,
                error=error,
                latency_seconds=round(perf_counter() - started, 6),
                usage=provider.last_metadata,
                checks=score(example, output),
            )
        )
        result = results[-1]
        outcome = (
            f"request error: {error.code}"
            if error is not None
            else "automatic checks PASS"
            if all(result.checks.values())
            else "automatic checks FAIL"
        )
        print(
            f"Case {case_number}/{len(examples)} {example.case_id}: "
            f"{outcome}; {result.latency_seconds:.1f}s",
            file=sys.stderr,
            flush=True,
        )
    return RunReport(
        run_id=run_id,
        started_at=started_at,
        deployment=deployment,
        dataset_version=dataset.version,
        dataset_sha256=dataset_sha256,
        variant=variant,
        results=results,
        summary=summarize(results),
        limitations=LIMITATIONS,
    )


def validate_destination(path: Path) -> None:
    if path.suffix.lower() != ".json":
        raise DemoError("--output must name a new .json file.")
    if path.exists() or path.is_symlink():
        raise DemoError("Output already exists. Choose a new file; reports are never overwritten.")
    path.parent.mkdir(parents=True, exist_ok=True)


def write_report(path: Path, report: RunReport) -> None:
    """Publish a complete report atomically, refusing even a concurrent overwrite."""
    validate_destination(path)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(report.model_dump_json(indent=2) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    except FileExistsError:
        raise DemoError("Output already exists; no report was overwritten.") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def configuration_status(settings: AISettings) -> dict[str, str | bool]:
    if settings.provider != "azure_foundry":
        return {
            "ready_to_attempt": False,
            "detail": (
                "Set AI_PROVIDER=azure_foundry, AI_MODEL, and AZURE_FOUNDRY_PROJECT_ENDPOINT."
            ),
        }
    try:
        # Adapter construction validates configuration only; it creates no SDK client or credential.
        FoundryProvider(model=settings.model, settings=FoundrySettings())
    except ValidationError:
        return {
            "ready_to_attempt": False,
            "detail": "Foundry endpoint or request limits are missing or invalid. See setup guide.",
        }
    except FoundryError as failure:
        return {"ready_to_attempt": False, "detail": failure.detail}
    return {
        "ready_to_attempt": True,
        "detail": (
            "Configuration format is valid. Azure login, roles, deployment, and quota unverified."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Allow paid Azure inference; no retries."
    )
    parser.add_argument("--preview", action="store_true", help="Show the first prompt offline.")
    parser.add_argument("--variant", choices=["baseline", "grounded"], default="grounded")
    parser.add_argument("--limit", type=int, default=1, help="Maximum requests, 1..24 (default 1).")
    parser.add_argument("--case-id", help="Select a single authored case ID.")
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument("--output", type=Path, help="New JSON report path; only used with --live.")
    args = parser.parse_args(argv)
    try:
        if args.live and args.preview:
            raise DemoError("--preview is offline; run --live separately to issue model requests.")
        if args.output is not None and not args.live:
            raise DemoError(
                "--output requires --live; offline validation produces no model scores."
            )
        dataset, dataset_sha256 = load_dataset(args.dataset)
        examples = select_examples(dataset, args.limit, args.case_id)
        settings = AISettings()
        status = configuration_status(settings)
        variant: Variant = "baseline" if args.variant == "baseline" else "grounded"
        if not args.live:
            print(
                json.dumps(
                    {
                        "mode": "offline_validation",
                        "dataset_version": dataset.version,
                        "dataset_sha256": dataset_sha256,
                        "dataset_cases": len(dataset.examples),
                        "selected_cases": [row.case_id for row in examples],
                        "variant": variant,
                        "prompt_version": PROMPT_VERSION,
                        "configuration": status,
                        "requests_made": 0,
                        "model_quality": "not_evaluated",
                    },
                    indent=2,
                )
            )
            if args.preview:
                print(build_prompt(examples[0].input, variant))
            return 0
        if not status["ready_to_attempt"]:
            raise DemoError(str(status["detail"]))
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:12]
        destination = args.output or ROOT / "output" / "foundry" / f"{run_id}.json"
        validate_destination(destination)
        provider = create_provider(settings)
        report = asyncio.run(
            run_evaluation(
                provider, dataset, dataset_sha256, examples, variant, settings.model, run_id
            )
        )
        write_report(destination, report)
        print(json.dumps(report.summary.model_dump(), indent=2))
        print(f"Report: {destination.resolve()}")
        print("Summary factual quality and evidence-to-claim support remain unassessed.")
        return int(report.summary.cases_passing_all_automatic_checks != len(examples))
    except DemoError as error:
        print(str(error), file=sys.stderr)
    except ValidationError:
        print("Dataset or environment configuration failed schema validation.", file=sys.stderr)
    except FoundryError as error:
        print(f"{error.code}: {error.detail}", file=sys.stderr)
    except OSError:
        print(
            "Could not read the dataset or write a new report. Check local paths.", file=sys.stderr
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
