"""Compare named Foundry deployments on frozen case sets. Offline by default.

Repeat --deployment, --variant or --strategy to run their Cartesian product.
The two augmented modes use read-only local lookups before one structured
generation per case. No model-selected tools, external retrieval or actions.
"""

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Literal
from uuid import uuid4

from ai_gateway.foundry import FoundryError, FoundryProvider, FoundrySettings
from ai_gateway.provider import AISettings
from pydantic import BaseModel, SerializeAsAny, ValidationError

from evaluation.case_prep import (
    DATASET_PATH,
    ROOT,
    CaseInput,
    Record,
    Variant,
    build_prompt,
    digest,
    evidence_sources,
    load_dataset,
)
from scripts.foundry_demo import (
    CaseResult,
    DemoError,
    RunReport,
    run_evaluation,
    validate_destination,
    write_report,
)

DATASETS = {
    "holdout": (
        DATASET_PATH.with_name("case-prep-holdout-v1.json"),
        "6a8146157e91dd39642b8534477c69febefef1538335d10f8a3f57d007e1e24f",
    ),
    "development": (
        DATASET_PATH,
        "e71882ca6c6d15143b52d8f0719b392574b708c9d87d54fe90db641766914aa2",
    ),
}
Strategy = Literal["direct", "retrieval", "tools"]


class Trace(Record):
    actual_prompt: str
    actual_prompt_sha256: str
    retrieved_source_ids: list[str]


class AugmentedResult(CaseResult, Trace):
    pass


class AugmentedRun(RunReport):
    strategy: Strategy
    # Keep the trace fields when writing through foundry_demo.write_report.
    results: list[SerializeAsAny[CaseResult]]


def augment(case: CaseInput, base: str, strategy: Strategy) -> Trace:
    """Re-rank relevant records without changing the full-source citation obligation."""
    if strategy == "direct":
        raise DemoError("Direct prompts do not have retrieval traces.")
    records = case.documents.records
    matching = [
        row
        for row in records
        if row.patient_id == case.patient_id and row.kind in {"referral", "summary"}
    ]
    if strategy == "retrieval":
        # Diversify the top two results, preserving source order within each kind.
        first = {
            kind: next((r for r in matching if r.kind == kind), None)
            for kind in ("referral", "summary")
        }
        matching = [r for r in first.values() if r is not None]
    ids = [row.source_id for row in matching]
    sources = evidence_sources(case)
    payload: dict[str, object] = {
        "retrieved_source_ids": ids,
        "documents": [{"source_id": key, "quote": sources[key]} for key in ids],
    }
    if strategy == "tools":
        # Fixed, allowlisted snapshot checks. The model cannot issue tool calls.
        payload["checks"] = {
            "unavailable": [
                key
                for key, status in [
                    ("patient", case.patient.state),
                    ("documents", case.documents.state),
                    ("eligibility", case.eligibility.state),
                ]
                if status == "unavailable"
            ],
            "identity_conflict": any(
                observed is not None and observed != case.patient_id
                for observed in [
                    case.patient.record_patient_id,
                    case.eligibility.record_patient_id,
                    *(record.patient_id for record in records),
                ]
            ),
            "request_conflict": len({row.request_reference for row in matching}) > 1,
            "human_review_required": True,
        }
    actual = base + f"\n{strategy.upper()}_JSON\n" + json.dumps(payload, sort_keys=True)
    return Trace(
        actual_prompt=actual, actual_prompt_sha256=digest(actual), retrieved_source_ids=ids
    )


class BenchmarkProvider(FoundryProvider):
    """Substitute the exact audited prompt at the provider boundary, preserving receipts."""

    def __init__(self, model: str, settings: FoundrySettings, traces: dict[str, Trace]) -> None:
        super().__init__(model=model, settings=settings)
        self.traces = traces

    async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        actual = self.traces[prompt].actual_prompt if self.traces else prompt
        return await super().generate_structured(actual, schema)


@dataclass(frozen=True)
class Job:
    deployment: str
    variant: Variant
    strategy: Strategy
    traces: dict[str, Trace]
    run_id: str


def attach_trace(report: RunReport, job: Job) -> RunReport:
    if job.strategy == "direct":
        return report
    rows: list[CaseResult] = [
        AugmentedResult(**row.model_dump(), **job.traces[row.prompt].model_dump())
        for row in report.results
    ]
    return AugmentedRun(
        **report.model_dump(exclude={"results"}), strategy=job.strategy, results=rows
    )


def run(args: argparse.Namespace) -> int:
    deployments: list[str] = args.deployment or []
    if not deployments:
        raise DemoError("Name at least one Foundry deployment with --deployment.")
    variants: list[Variant] = args.variant or ["grounded"]
    strategies: list[Strategy] = args.strategy or ["direct"]
    for values in (deployments, variants, strategies):
        if len(values) != len(set(values)):
            raise DemoError("Do not repeat an identical deployment, variant or strategy.")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,59}", d) for d in deployments):
        raise DemoError("Invalid deployment name. Use up to 60 letters, digits, _, - or .")
    path, pinned = DATASETS[args.dataset]
    dataset, sha = load_dataset(path)
    if sha != pinned:
        raise DemoError("Dataset differs from the frozen benchmark.")
    requests = len(dataset.examples) * len(deployments) * len(variants) * len(strategies)
    if args.live and (args.max_requests is None or args.max_output_tokens is None):
        raise DemoError("--live requires both --max-requests and --max-output-tokens.")
    if args.max_output_tokens is not None and not 1 <= args.max_output_tokens <= 16384:
        raise DemoError("--max-output-tokens must be between 1 and 16384 per request.")
    if requests > 288 or (
        args.max_requests is not None and not requests <= args.max_requests <= 288
    ):
        raise DemoError(f"Plan requires {requests} requests. Supply a sufficient cap up to 288.")
    jobs = []
    for deployment, variant, strategy in product(deployments, variants, strategies):
        traces = {}
        for row in dataset.examples:
            base = build_prompt(row.input, variant)
            if strategy != "direct":
                traces[base] = augment(row.input, base, strategy)
        jobs.append(Job(deployment, variant, strategy, traces, uuid4().hex))
    if not args.live:
        print(
            json.dumps(
                {
                    "mode": "offline_validation",
                    "dataset_version": dataset.version,
                    "dataset_sha256": sha,
                    "deployments": deployments,
                    "variants": variants,
                    "strategies": strategies,
                    "planned_requests": requests,
                    "requests_made": 0,
                    "max_output_tokens": args.max_output_tokens,
                },
                indent=2,
            )
        )
        return 0

    settings = FoundrySettings(max_output_tokens=args.max_output_tokens)
    # Preflight every deployment name, output path and request cap before any calls.
    pending = []
    for job in jobs:
        ai = AISettings(model=job.deployment)
        if ai.provider != "azure_foundry":
            raise DemoError("Set AI_PROVIDER=azure_foundry before running live.")
        provider = BenchmarkProvider(ai.model, settings, job.traces)
        destination = args.output_dir / (
            f"{job.deployment}-{job.variant}-{job.strategy}-{job.run_id}.json"
        )
        validate_destination(destination)
        pending.append((provider, job, destination))

    failures = 0
    for provider, job, destination in pending:
        report = asyncio.run(
            run_evaluation(
                provider,
                dataset,
                sha,
                dataset.examples,
                job.variant,
                job.deployment,
                job.run_id,
            )
        )
        write_report(destination, attach_trace(report, job))
        failures += report.summary.request_or_schema_failures
        print(
            f"{destination} · {report.summary.cases_passing_all_automatic_checks}/"
            f"{len(dataset.examples)} passed"
        )
    return int(failures > 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--deployment", action="append", help="Foundry deployment overriding AI_MODEL."
    )
    parser.add_argument("--variant", action="append", choices=["baseline", "grounded"])
    parser.add_argument("--strategy", action="append", choices=["direct", "retrieval", "tools"])
    parser.add_argument("--dataset", choices=DATASETS, default="holdout")
    parser.add_argument("--live", action="store_true", help="Allow paid Azure calls.")
    parser.add_argument("--max-requests", type=int, help="Total call ceiling across all reports.")
    parser.add_argument("--max-output-tokens", type=int, help="Output tokens per request.")
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "output" / "foundry" / "benchmarks"
    )
    try:
        return run(parser.parse_args(argv))
    except DemoError as error:
        print(str(error), file=sys.stderr)
    except (ValidationError, FoundryError, OSError):
        print(
            "Check the frozen dataset, destination, Azure environment and deployments.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
