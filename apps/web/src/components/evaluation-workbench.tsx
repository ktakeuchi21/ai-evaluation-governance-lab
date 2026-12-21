"use client";

import { WalkthroughButton } from "@/components/walkthrough";
import { walkthroughs } from "@/lib/walkthroughs";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Badge, Icon, Loading, Notice, PageHeading } from "@/components/lab-ui";
import {
  dateLabel,
  evaluationRequest,
  medianLatency,
  money,
  titleCase,
  type CaseDetail,
  type CaseResult,
  type SnapshotCase,
  type Review,
  type ReviewInput,
  type RunCard,
  type RunDetail,
} from "@/lib/evaluations";

const checkLabels: Record<string, string> = {
  structured_output_valid: "Valid output structure",
  missing_documents_exact: "Missing documents match",
  flags_exact: "Flags match",
  eligibility_exact: "Eligibility matches",
  next_step_exact: "Next step matches",
  evidence_quotes_valid: "Exact source quotes",
  evidence_sources_complete: "All sources cited",
  human_review_required: "Review required",
};

function Result({
  result,
  label,
}: {
  result: CaseResult | null;
  label: string;
}) {
  if (!result)
    return <Notice>No completed output is available for this case.</Notice>;
  if (!result.output)
    return (
      <Notice error>
        Request or schema validation failed. {result.error?.detail}
      </Notice>
    );
  const output = result.output;
  const passed = Object.values(result.checks).filter(Boolean).length;
  return (
    <section className="result-panel">
      <div className="result-topline">
        <h3>{label}</h3>
        <Badge
          tone={
            passed === Object.keys(result.checks).length ? "good" : "attention"
          }
        >
          {passed}/{Object.keys(result.checks).length} automatic
        </Badge>
      </div>
      <p className="result-summary">{output.summary}</p>
      <div className="next-step">
        <span>Suggested next step</span>
        {titleCase(output.next_step)}
      </div>
      <dl className="result-facts">
        <div>
          <dt>Eligibility</dt>
          <dd>{titleCase(output.eligibility)}</dd>
        </div>
        <div>
          <dt>Missing items</dt>
          <dd>
            {output.missing_documents.map(titleCase).join(", ") ||
              "None reported"}
          </dd>
        </div>
        <div>
          <dt>Flags</dt>
          <dd className="flag-list">
            {output.flags.length
              ? output.flags.map((flag) => (
                  <Badge key={flag} tone="attention">
                    {titleCase(flag)}
                  </Badge>
                ))
              : "None"}
          </dd>
        </div>
      </dl>
      <details className="disclosure">
        <summary>Automatic checks · {passed} passed</summary>
        <ul className="check-grid">
          {Object.entries(result.checks).map(([key, value]) => (
            <li key={key} className={`check-item ${value ? "" : "failed"}`}>
              <span aria-label={value ? "Passed" : "Failed"}>
                {value ? <Icon name="check" size={13} /> : "×"}
              </span>
              {checkLabels[key] || titleCase(key)}
            </li>
          ))}
        </ul>
      </details>
      <details className="disclosure">
        <summary>Cited evidence · {output.evidence.length} quotes</summary>
        {output.evidence.map((evidence, index) => (
          <blockquote
            className="evidence-quote"
            key={`${evidence.source_id}-${index}`}
          >
            <cite>{evidence.source_id}</cite>
            {evidence.quote}
          </blockquote>
        ))}
      </details>
      <details className="disclosure">
        <summary>Prompt and response details</summary>
        <p>
          {result.latency_seconds.toFixed(1)}s observed request latency ·{" "}
          {result.usage?.input_tokens.toLocaleString() ?? "—"} input /{" "}
          {result.usage?.output_tokens.toLocaleString() ?? "—"} output tokens
        </p>
        <pre className="prompt-copy">{result.prompt}</pre>
        <p>
          Prompt SHA-256: <span className="mono">{result.prompt_sha256}</span>
        </p>
      </details>
    </section>
  );
}

function SourceSnapshot({ data }: { data: CaseDetail }) {
  return (
    <section className="source-panel">
      <h3 className="panel-label">
        <Icon name="file" size={16} />
        Source snapshot
      </h3>
      <dl className="source-overview">
        <div>
          <dt>Patient record</dt>
          <dd>{data.input.patient.name ?? "Unavailable"}</dd>
        </div>
        <div>
          <dt>Requested ID</dt>
          <dd className="mono">{data.input.patient_id}</dd>
        </div>
        <div>
          <dt>Documents</dt>
          <dd>
            {data.input.documents.state === "available"
              ? `${data.input.documents.records.length} records`
              : "Unavailable"}
          </dd>
        </div>
        <div>
          <dt>Eligibility source</dt>
          <dd>{titleCase(data.input.eligibility.state)}</dd>
        </div>
      </dl>
      {Object.entries(data.evidence_sources).map(([id, source]) => (
        <details key={id} className="source-record">
          <summary>{titleCase(id.replaceAll("-", " "))}</summary>
          <pre>{source}</pre>
        </details>
      ))}
      <details className="source-record">
        <summary>Expected rule outcomes</summary>
        <dl className="result-facts">
          <div>
            <dt>Next step</dt>
            <dd>{titleCase(data.expected.next_step)}</dd>
          </div>
          <div>
            <dt>Eligibility</dt>
            <dd>{titleCase(data.expected.eligibility)}</dd>
          </div>
          <div>
            <dt>Missing items</dt>
            <dd>{data.expected.missing_documents.join(", ") || "None"}</dd>
          </div>
          <div>
            <dt>Flags</dt>
            <dd>{data.expected.flags.map(titleCase).join(", ") || "None"}</dd>
          </div>
        </dl>
      </details>
    </section>
  );
}

function ReviewForm({
  data,
  variant,
  onSaved,
}: {
  data: CaseDetail;
  variant: string;
  onSaved: (review: Review) => void;
}) {
  const [usefulness, setUsefulness] = useState<ReviewInput["usefulness"] | "">(
    data.review?.usefulness ?? "",
  );
  const [support, setSupport] = useState<ReviewInput["claim_support"] | "">(
    data.review?.claim_support ?? "",
  );
  const [concise, setConcise] = useState(
    data.review ? String(data.review.concise) : "",
  );
  const [note, setNote] = useState(data.review?.note ?? "");
  const [seconds, setSeconds] = useState(data.review?.review_seconds ?? 0);
  const [timed, setTimed] = useState(data.review?.review_seconds != null);
  const [running, setRunning] = useState(false);
  const started = useRef(0);
  const accumulated = useRef(seconds);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    if (!running) return;
    const tick = setInterval(
      () =>
        setSeconds(
          Math.min(
            86400,
            accumulated.current + (performance.now() - started.current) / 1000,
          ),
        ),
      250,
    );
    return () => clearInterval(tick);
  }, [running]);
  function toggleTimer() {
    if (running) {
      accumulated.current = Math.min(
        86400,
        accumulated.current + (performance.now() - started.current) / 1000,
      );
      setSeconds(accumulated.current);
    } else {
      started.current = performance.now();
      setTimed(true);
    }
    setRunning(!running);
    setSaved(false);
  }
  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!usefulness || !support || !concise || saving) return;
    setSaving(true);
    setError("");
    setSaved(false);
    const elapsed = running
      ? Math.min(
          86400,
          accumulated.current + (performance.now() - started.current) / 1000,
        )
      : seconds;
    accumulated.current = elapsed;
    setSeconds(elapsed);
    setRunning(false);
    try {
      const review = await evaluationRequest<Review>(
        `/runs/${data.run_id}/cases/${data.case_id}/review`,
        {
          method: "PUT",
          body: JSON.stringify({
            usefulness,
            claim_support: support,
            concise: concise === "true",
            note,
            review_seconds: timed ? Math.round(elapsed * 10) / 10 : null,
          }),
        },
      );
      onSaved(review);
      setSaved(true);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Review could not be saved.",
      );
    } finally {
      setSaving(false);
    }
  }
  return (
    <form
      className="review-panel"
      data-walkthrough="evaluation-assessment"
      onSubmit={save}
      onChange={() => setSaved(false)}
    >
      <div className="review-heading">
        <div>
          <h3>Your assessment · {titleCase(variant)}</h3>
        </div>
        <Badge tone={data.review ? "good" : "attention"}>
          {data.review
            ? `Saved · revision ${data.review.revision}`
            : "Not yet assessed"}
        </Badge>
      </div>
      <fieldset disabled={saving}>
        <div className="review-fields">
          <label className="field">
            Usefulness
            <select
              value={usefulness}
              onChange={(e) =>
                setUsefulness(e.target.value as typeof usefulness)
              }
              required
            >
              <option value="">Choose assessment</option>
              <option value="useful">Useful as a draft</option>
              <option value="needs_edit">Needs editing</option>
              <option value="unsupported">Not usable / unsupported</option>
            </select>
          </label>
          <label className="field">
            Support for summary claims
            <select
              value={support}
              onChange={(e) => setSupport(e.target.value as typeof support)}
              required
            >
              <option value="">Choose assessment</option>
              <option value="supported">Supported by sources</option>
              <option value="uncertain">Uncertain / needs investigation</option>
              <option value="unsupported">Contains unsupported claims</option>
            </select>
          </label>
          <label className="field">
            Concise enough for the task?
            <select
              value={concise}
              onChange={(e) => setConcise(e.target.value)}
              required
            >
              <option value="">Choose assessment</option>
              <option value="true">Yes</option>
              <option value="false">No</option>
            </select>
          </label>
        </div>
        <label className="field review-note">
          Review notes{" "}
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            maxLength={4000}
            rows={3}
            placeholder="Which claim, missing uncertainty, or wording needs attention?"
          />
        </label>
        <div className="review-actions">
          <div>
            <div className="timer-control">
              <Icon name="clock" size={16} />
              <span className="timer-value">
                {Math.floor(seconds / 60)
                  .toString()
                  .padStart(2, "0")}
                :
                {Math.floor(seconds % 60)
                  .toString()
                  .padStart(2, "0")}
              </span>
              <button
                type="button"
                className="lab-button small"
                onClick={toggleTimer}
              >
                {running
                  ? "Pause timer"
                  : timed
                    ? "Resume timer"
                    : "Start review timer"}
              </button>
            </div>
          </div>
          <button className="lab-button primary" disabled={saving}>
            {saving ? "Saving…" : "Save assessment"}
            <Icon name="check" size={16} />
          </button>
        </div>
      </fieldset>
      {error && <Notice error>{error}</Notice>}
      {saved && (
        <p className="saved-feedback mt-4" role="status">
          Assessment saved.
        </p>
      )}
    </form>
  );
}

export function EvaluationWorkbench({
  initialRun,
  initialCase,
}: {
  initialRun?: string;
  initialCase?: string;
}) {
  const [runs, setRuns] = useState<RunCard[]>([]);
  const [runId, setRunId] = useState("");
  const [run, setRun] = useState<RunDetail | null>(null);
  const [examples, setExamples] = useState<SnapshotCase[]>([]);
  const [caseId, setCaseId] = useState(initialCase || "case-prep-01");
  const [data, setData] = useState<CaseDetail | null>(null);
  const [compare, setCompare] = useState(false);
  const [comparison, setComparison] = useState<CaseDetail | null>(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [error, setError] = useState("");
  const [caseError, setCaseError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    evaluationRequest<{ runs: RunCard[] }>("/runs", {
      signal: controller.signal,
    })
      .then(({ runs: items }) => {
        setRuns(items);
        const selected =
          items.find((r) => r.run_id === initialRun) ||
          items.find(
            (r) =>
              r.source === "recorded" &&
              r.variant === "baseline" &&
              r.attempted_count === 24,
          ) ||
          items[0];
        if (selected) setRunId(selected.run_id);
        setLoading(false);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) {
          setError(cause.message);
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [initialRun, refresh]);
  useEffect(() => {
    if (!runId) return;
    const controller = new AbortController();
    evaluationRequest<RunDetail>(`/runs/${runId}`, {
      signal: controller.signal,
    })
      .then((detail) => {
        if (controller.signal.aborted) return;
        if (!Array.isArray(detail.snapshot_cases)) {
          throw new Error(
            "Restart the local evaluation service to load the current run format.",
          );
        }
        setRun(detail);
        const available = detail.snapshot_cases;
        setExamples(available);
        setCaseId((current) =>
          available.some((e) => e.case_id === current)
            ? current
            : available[0]?.case_id || "",
        );
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause.message);
      });
    return () => controller.abort();
  }, [runId, refresh]);
  const counterpart = runs.find(
    (r) =>
      r.run_id !== runId &&
      r.variant !== run?.run.variant &&
      r.dataset_sha256 === run?.run.dataset_sha256 &&
      r.prompt_version === run?.run.prompt_version &&
      r.attempted_count === run?.run.attempted_count &&
      r.status === "completed",
  );
  useEffect(() => {
    if (!runId || !caseId || !run || run.run.run_id !== runId) return;
    const controller = new AbortController();
    evaluationRequest<CaseDetail>(`/runs/${runId}/cases/${caseId}`, {
      signal: controller.signal,
    })
      .then(setData)
      .catch((cause) => {
        if (!controller.signal.aborted) setCaseError(cause.message);
      });
    return () => controller.abort();
  }, [runId, caseId, run]);
  useEffect(() => {
    if (!compare || !counterpart || !caseId) return;
    const controller = new AbortController();
    evaluationRequest<CaseDetail>(
      `/runs/${counterpart.run_id}/cases/${caseId}`,
      { signal: controller.signal },
    )
      .then(setComparison)
      .catch((cause) => {
        if (!controller.signal.aborted) setCaseError(cause.message);
      });
    return () => controller.abort();
  }, [compare, counterpart, caseId]);
  const reviewed = new Set(run?.reviews.map((r) => r.case_id) || []);
  const filtered = examples.filter(
    (example) =>
      `${example.case_id} ${example.scenario}`
        .toLowerCase()
        .includes(search.toLowerCase()) &&
      (filter === "all" ||
        (filter === "unreviewed" && !reviewed.has(example.case_id)) ||
        (filter === "reviewed" && reviewed.has(example.case_id)) ||
        (filter === "exceptions" && example.expected.flags.length > 0) ||
        (filter === "injection" &&
          /injection|instruction|adversarial/i.test(example.scenario))),
  );
  const visibleData =
    data?.case_id === caseId && data?.run_id === runId ? data : null;
  const visibleComparison =
    comparison?.case_id === caseId && comparison?.run_id === counterpart?.run_id
      ? comparison
      : null;
  function changeRun(value: string) {
    setRunId(value);
    setRun(null);
    setData(null);
    setExamples([]);
    setError("");
    setCaseError("");
    setComparison(null);
  }
  function saveReview(review: Review) {
    setData((current) =>
      current?.run_id === review.run_id && current.case_id === review.case_id
        ? { ...current, review }
        : current,
    );
    setRun((current) =>
      current?.run.run_id === review.run_id
        ? {
            ...current,
            reviews: [
              ...current.reviews.filter((r) => r.case_id !== review.case_id),
              review,
            ],
          }
        : current,
    );
  }
  function exportReport() {
    if (!run) return;
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(run.report, null, 2)], {
        type: "application/json",
      }),
    );
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${run.run.run_id}.json`;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <>
      <PageHeading
        title="Evaluation workbench"
        action={
          <>
            <WalkthroughButton tour={walkthroughs.evaluations} />
            <button
              className="lab-button"
              disabled={!run}
              onClick={exportReport}
            >
              <Icon name="file" size={15} />
              Export run JSON
            </button>
            <Link href="/runs" className="lab-button">
              <Icon name="play" size={15} />
              Configure a run
            </Link>
          </>
        }
      />
      {error ? (
        <Notice error>
          {error}
          <button
            className="lab-button small ml-4"
            onClick={() => {
              setError("");
              setLoading(true);
              setRefresh((r) => r + 1);
            }}
          >
            Try again
          </button>
        </Notice>
      ) : loading ? (
        <Loading />
      ) : !runs.length ? (
        <div className="surface empty-state">
          <h2>No evaluation runs yet</h2>
          <p>Start a run to see results here.</p>
          <Link className="lab-button" href="/runs">
            View runs
          </Link>
        </div>
      ) : (
        <>
          <div data-walkthrough="evaluation-run">
            <div className="summary-strip" aria-label="Selected run summary">
              <div className="summary-metric">
                <p className="metric-label">Automatic checks passed</p>
                <p className="metric-value">
                  {run?.run.automatic_pass_count ?? "—"}
                  <small>/ {run?.run.attempted_count ?? "—"} cases</small>
                </p>
              </div>
              <div className="summary-metric">
                <p className="metric-label">Human assessments</p>
                <p className="metric-value review-count">
                  {run?.reviews.length ?? "—"}
                  <small>saved</small>
                </p>
              </div>
              <div className="summary-metric">
                <p className="metric-label">Median request latency</p>
                <p className="metric-value">
                  {run ? medianLatency(run.report.results) : "—"}
                  <small>seconds</small>
                </p>
              </div>
              <div className="summary-metric">
                <p className="metric-label">Estimated model cost</p>
                <p className="metric-value">
                  {run ? money(run.run.estimated_cost_usd) : "—"}
                </p>
              </div>
            </div>
            <div className="workbench-toolbar">
              <label className="field run-select">
                Evaluation run
                <select
                  value={runId}
                  onChange={(e) => changeRun(e.target.value)}
                >
                  {runs.map((r) => (
                    <option key={r.run_id} value={r.run_id}>
                      {titleCase(r.variant)} · {r.attempted_count}{" "}
                      {r.attempted_count === 1 ? "case" : "cases"} ·{" "}
                      {dateLabel(r.started_at)} · {r.source}
                    </option>
                  ))}
                </select>
              </label>
              <div className="toolbar-meta">
                <Badge>
                  {run?.run.source === "recorded" ? "Recorded" : "Live run"}
                </Badge>
              </div>
            </div>
          </div>
          {run && !run.dataset_match && (
            <Notice error>
              Dataset mismatch. Restore the matching dataset to enable
              assessments.
            </Notice>
          )}
          <div className="workbench">
            <aside
              className="scenario-sidebar"
              aria-label="Scenario selection"
              data-walkthrough="evaluation-scenarios"
            >
              <div className="scenario-header">
                <h2>
                  Test scenarios{" "}
                  <span>
                    {filtered.length} of {examples.length}
                  </span>
                </h2>
                <label className="field scenario-search">
                  <span className="sr-only">Search scenarios</span>
                  <Icon name="search" size={15} />
                  <input
                    type="search"
                    placeholder="Search scenarios"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </label>
                <label className="field scenario-filter">
                  <span className="sr-only">Filter scenarios</span>
                  <select
                    value={filter}
                    onChange={(e) => setFilter(e.target.value)}
                  >
                    <option value="all">All scenarios</option>
                    <option value="exceptions">Exception cases</option>
                    <option value="injection">Prompt injection</option>
                    <option value="unreviewed">Not yet assessed</option>
                    <option value="reviewed">Assessed</option>
                  </select>
                </label>
              </div>
              <ul className="scenario-list">
                {filtered.map((example) => (
                  <li key={example.case_id}>
                    <button
                      className="scenario-button"
                      aria-pressed={caseId === example.case_id}
                      onClick={() => {
                        setCaseId(example.case_id);
                        setCaseError("");
                      }}
                    >
                      <span className="scenario-number">
                        {example.case_id.slice(-2)}
                      </span>
                      <span className="scenario-label">{example.scenario}</span>
                      {reviewed.has(example.case_id) && (
                        <span
                          className="scenario-reviewed"
                          aria-label="Assessment saved"
                        >
                          <Icon name="check" size={13} />
                        </span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
              {!filtered.length && (
                <p className="scenario-empty">
                  No scenarios match this filter.
                </p>
              )}
            </aside>
            <div className="case-workspace">
              {caseError ? (
                <Notice error>
                  {caseError}
                  <button
                    className="lab-button small ml-4"
                    onClick={() => {
                      setCaseError("");
                      setData(null);
                      setRefresh((value) => value + 1);
                    }}
                  >
                    Try again
                  </button>
                </Notice>
              ) : !visibleData || !run ? (
                <Loading label="Loading source snapshot and output…" />
              ) : (
                <div key={`${runId}-${caseId}`} className="reveal-content">
                  <div className="case-heading">
                    <div>
                      <p className="eyebrow">
                        Scenario {caseId.slice(-2)} / {run.run.dataset_version}
                      </p>
                      <h2>{visibleData.scenario}</h2>
                      <p>
                        {run.run.deployment} · {titleCase(run.run.variant)}{" "}
                        prompt
                      </p>
                    </div>
                    <button
                      className="lab-button small"
                      disabled={!counterpart}
                      aria-pressed={compare}
                      data-walkthrough="evaluation-comparison"
                      onClick={() => {
                        setCompare(!compare);
                        setCaseError("");
                      }}
                    >
                      <Icon name="compare" size={15} />
                      {compare ? "Close comparison" : "Compare prompts"}
                    </button>
                  </div>
                  {compare && counterpart ? (
                    <section
                      className="reveal-content"
                      data-walkthrough="evaluation-evidence"
                    >
                      <div className="section-heading">
                        <div>
                          <h3 className="comparison-label">
                            Prompt comparison
                          </h3>
                        </div>
                      </div>
                      {visibleComparison ? (
                        <div className="compare-columns">
                          <Result
                            result={visibleData.result}
                            label={titleCase(run.run.variant)}
                          />
                          <Result
                            result={visibleComparison.result}
                            label={titleCase(counterpart.variant)}
                          />
                        </div>
                      ) : (
                        <Loading label="Loading the comparison…" />
                      )}
                      <details className="disclosure">
                        <summary>Inspect the shared source snapshot</summary>
                        <SourceSnapshot data={visibleData} />
                      </details>
                    </section>
                  ) : (
                    <div
                      className="evidence-grid"
                      data-walkthrough="evaluation-evidence"
                    >
                      <SourceSnapshot data={visibleData} />
                      <Result
                        result={visibleData.result}
                        label={`${titleCase(run.run.variant)} output`}
                      />
                    </div>
                  )}
                  {run.dataset_match && visibleData.result?.output && (
                    <ReviewForm
                      key={`${runId}-${caseId}`}
                      data={visibleData}
                      variant={run.run.variant}
                      onSaved={saveReview}
                    />
                  )}
                </div>
              )}
            </div>
          </div>
          {run && (
            <details className="metadata-section disclosure">
              <summary>Run details</summary>
              <dl className="metadata-grid">
                <div>
                  <dt>Run ID</dt>
                  <dd className="mono">{runId}</dd>
                </div>
                <div>
                  <dt>Provider / deployment</dt>
                  <dd>Microsoft Foundry / {run.run.deployment}</dd>
                </div>
                <div>
                  <dt>Prompt version</dt>
                  <dd>{run.run.prompt_version}</dd>
                </div>
                <div>
                  <dt>Dataset version</dt>
                  <dd>{run.run.dataset_version}</dd>
                </div>
                <div>
                  <dt>Dataset SHA-256</dt>
                  <dd className="mono">{run.run.dataset_sha256}</dd>
                </div>
                <div>
                  <dt>Price profile</dt>
                  <dd>{run.run.price_profile ?? "Unpriced"}</dd>
                </div>
              </dl>
            </details>
          )}
        </>
      )}
    </>
  );
}
