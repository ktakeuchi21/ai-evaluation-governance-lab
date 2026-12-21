"use client";

import { WalkthroughButton } from "@/components/walkthrough";
import { walkthroughs } from "@/lib/walkthroughs";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Badge, Icon, Loading, Notice, PageHeading } from "@/components/lab-ui";
import {
  activeJob,
  dateLabel,
  evaluationRequest,
  money,
  titleCase,
  type Configuration,
  type Job,
  type RunCard,
  type Variant,
} from "@/lib/evaluations";

export function EvaluationRuns() {
  const [runs, setRuns] = useState<RunCard[]>([]);
  const [config, setConfig] = useState<Configuration | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [variant, setVariant] = useState<Variant>("grounded");
  const [dataset, setDataset] = useState("case-prep-v1");
  const [limit, setLimit] = useState(1);
  const [tokens, setTokens] = useState(4096);
  const [ack, setAck] = useState(false);
  const [job, setJob] = useState<Job | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [jobError, setJobError] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const request = useRef<{ key: string; id: string } | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      evaluationRequest<{ runs: RunCard[] }>("/runs", {
        signal: controller.signal,
      }),
      evaluationRequest<Configuration>("/config", {
        signal: controller.signal,
      }),
    ])
      .then(([list, settings]) => {
        setRuns(list.runs);
        setConfig(settings);
        if (settings.active_job) setJob(settings.active_job);
        setLoading(false);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) {
          setError(cause.message);
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [refresh]);
  const jobId = job?.job_id;
  const isActive = activeJob(job);
  useEffect(() => {
    if (!jobId || !isActive) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const updated = await evaluationRequest<Job>(`/jobs/${jobId}`, {
          signal: controller.signal,
        });
        if (controller.signal.aborted) return;
        setJob(updated);
        setJobError("");
        if (activeJob(updated)) timer = setTimeout(poll, 1800);
        else {
          request.current = null;
          setRefresh((n) => n + 1);
        }
      } catch (cause) {
        if (!controller.signal.aborted) {
          setJobError(
            cause instanceof Error
              ? cause.message
              : "Progress could not be loaded.",
          );
          timer = setTimeout(poll, 5000);
        }
      }
    }
    timer = setTimeout(poll, 1200);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [jobId, isActive]);
  const maxCases = Math.min(
    config?.limits.max_cases ?? 24,
    config?.datasets.find((d) => d.version === dataset)?.case_count ?? 24,
  );
  const planning =
    limit * (config?.pricing.per_case_planning_estimate_usd ?? 0.02);
  async function start(event: React.FormEvent) {
    event.preventDefault();
    if (!config?.provider.ready_to_attempt || !ack || submitting || isActive)
      return;
    const key = JSON.stringify([dataset, variant, limit, tokens]);
    if (request.current?.key !== key)
      request.current = { key, id: crypto.randomUUID() };
    setSubmitting(true);
    setJobError("");
    try {
      const created = await evaluationRequest<Job>("/jobs", {
        method: "POST",
        body: JSON.stringify({
          request_id: request.current.id,
          dataset_version: dataset,
          variant,
          limit,
          max_output_tokens: tokens,
          acknowledge_cost: true,
        }),
      });
      setJob(created);
      setAck(false);
      setRefresh((n) => n + 1);
    } catch (cause) {
      setJobError(
        `${cause instanceof Error ? cause.message : "The run could not be started."} Retry unchanged settings to reuse the same request ID.`,
      );
    } finally {
      setSubmitting(false);
    }
  }
  async function cancel() {
    if (!job || cancelling) return;
    setCancelling(true);
    setJobError("");
    try {
      setJob(
        await evaluationRequest<Job>(`/jobs/${job.job_id}/cancel`, {
          method: "POST",
          body: "{}",
        }),
      );
    } catch (cause) {
      setJobError(
        cause instanceof Error
          ? cause.message
          : "Cancellation could not be confirmed.",
      );
    } finally {
      setCancelling(false);
    }
  }
  return (
    <>
      <PageHeading
        title="Evaluation runs"
        action={
          <>
            <WalkthroughButton tour={walkthroughs.runs} />
            <Link href="/evaluations" className="lab-button">
              Open workbench
              <Icon name="arrow" size={16} />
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
              setRefresh((n) => n + 1);
            }}
          >
            Try again
          </button>
        </Notice>
      ) : loading ? (
        <Loading label="Loading runs and provider configuration…" />
      ) : (
        <div className="runs-layout">
          <section className="surface" data-walkthrough="runs-history">
            <div className="section-heading">
              <div>
                <h2>Run history</h2>
                <p>{runs.length} saved runs</p>
              </div>
              <button
                className="lab-button small"
                onClick={() => setRefresh((n) => n + 1)}
              >
                Refresh
              </button>
            </div>
            {!runs.length ? (
              <div className="empty-state">
                <h3>No results yet</h3>
                <p>Start a run to see results here.</p>
              </div>
            ) : (
              runs.map((run) => (
                <article className="run-row" key={run.run_id}>
                  <div>
                    <h3>
                      {titleCase(run.variant)} prompt{" "}
                      <Badge>{run.source}</Badge>
                      <Badge
                        tone={run.status === "completed" ? "good" : "attention"}
                      >
                        {titleCase(run.status)}
                      </Badge>
                    </h3>
                    <p>
                      {dateLabel(run.started_at)} · {run.deployment} ·{" "}
                      {run.dataset_version}
                    </p>
                    <p className="mono">{run.run_id}</p>
                    <dl>
                      <div>
                        <dt>Automatic checks</dt>
                        <dd>
                          {run.automatic_pass_count}/{run.attempted_count} cases
                        </dd>
                      </div>
                      <div>
                        <dt>Assessments</dt>
                        <dd>{run.review_count} saved</dd>
                      </div>
                      <div>
                        <dt>Token cost estimate</dt>
                        <dd>{money(run.estimated_cost_usd)}</dd>
                      </div>
                    </dl>
                  </div>
                  <div className="run-row-actions">
                    <Link
                      href={`/evaluations?run=${encodeURIComponent(run.run_id)}`}
                      className="lab-button small"
                    >
                      Inspect
                      <Icon name="arrow" size={14} />
                    </Link>
                  </div>
                </article>
              ))
            )}
          </section>
          {config && (
            <aside className="surface live-panel">
              <h2>Start a live run</h2>
              <div className="live-status" data-walkthrough="runs-provider">
                <strong>
                  {config.provider.ready_to_attempt
                    ? "Live runs enabled"
                    : "Live runs disabled"}
                </strong>
                {!config.provider.ready_to_attempt && (
                  <details className="disclosure">
                    <summary>Setup details</summary>
                    <p>{config.provider.detail}</p>
                  </details>
                )}
              </div>
              <form onSubmit={start}>
                <fieldset disabled={submitting || isActive}>
                  <div data-walkthrough="runs-configuration">
                    <label className="field">
                      Dataset
                      <select
                        value={dataset}
                        onChange={(e) => {
                          setDataset(e.target.value);
                          setLimit(1);
                          setAck(false);
                        }}
                      >
                        {config.datasets.map((d) => (
                          <option value={d.version} key={d.version}>
                            {d.version} · {d.case_count} cases
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="field">
                      Prompt variant
                      <select
                        value={variant}
                        onChange={(e) => {
                          setVariant(e.target.value as Variant);
                          setAck(false);
                        }}
                      >
                        <option value="baseline">Baseline</option>
                        <option value="grounded">Grounded</option>
                      </select>
                    </label>
                    <label className="field">
                      Number of requests · 1–{maxCases}
                      <input
                        type="number"
                        min={1}
                        max={maxCases}
                        required
                        value={limit}
                        onChange={(e) => {
                          setLimit(Number(e.target.value));
                          setAck(false);
                        }}
                      />
                    </label>
                    <p className="cost-note">
                      Runs the first {limit} {limit === 1 ? "case" : "cases"} in
                      dataset order.
                    </p>
                  </div>
                  <div data-walkthrough="runs-cost">
                    <details className="disclosure">
                      <summary>Output limit and pricing</summary>
                      <label className="field">
                        Maximum output tokens per request
                        <input
                          type="number"
                          value={tokens}
                          min={128}
                          max={config.limits.max_output_tokens}
                          required
                          onChange={(e) => {
                            setTokens(Number(e.target.value));
                            setAck(false);
                          }}
                        />
                      </label>
                      <p>
                        USD {config.pricing.input_usd_per_million} / million
                        input tokens; USD{" "}
                        {config.pricing.output_usd_per_million} / million output
                        tokens. Profile verified {config.pricing.verified_at}.{" "}
                        <a
                          className="text-link"
                          href={config.pricing.source_url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Azure pricing source
                        </a>
                      </p>
                    </details>
                    <div className="cost-preview">
                      <span>Planning estimate</span>
                      <strong>{money(planning)}</strong>
                    </div>
                    <label className="checkbox-field">
                      <input
                        type="checkbox"
                        checked={ack}
                        onChange={(e) => setAck(e.target.checked)}
                        required
                      />
                      <span>
                        I agree to the model usage charges for this run.
                      </span>
                    </label>
                    <button
                      className="lab-button primary w-full"
                      disabled={
                        !config.provider.ready_to_attempt ||
                        !ack ||
                        submitting ||
                        isActive ||
                        limit < 1 ||
                        limit > maxCases
                      }
                    >
                      <Icon name="play" size={14} />
                      {submitting
                        ? "Starting…"
                        : `Start ${limit} ${limit === 1 ? "request" : "requests"}`}
                    </button>
                  </div>
                </fieldset>
              </form>
              {jobError && <Notice error>{jobError}</Notice>}
              {job && (
                <section
                  className="job-progress"
                  aria-live="polite"
                  data-walkthrough="runs-progress"
                >
                  <h3>
                    {titleCase(job.state)} · {titleCase(job.variant)}
                  </h3>
                  <progress
                    aria-label="Completed model requests"
                    value={job.completed_cases}
                    max={job.total_cases}
                  />
                  <p>
                    {job.completed_cases} of {job.total_cases} requests
                    completed · {job.started_cases} started.
                  </p>
                  {job.current_case_id && (
                    <p>
                      {isActive ? "Current request" : "Last in-flight request"}:{" "}
                      {job.current_case_id}
                    </p>
                  )}
                  {job.error && <Notice error>{job.error}</Notice>}
                  {isActive ? (
                    <>
                      <button
                        className="lab-button small mt-3"
                        type="button"
                        onClick={cancel}
                        disabled={cancelling}
                      >
                        {cancelling
                          ? "Requesting cancellation…"
                          : "Cancel remaining requests"}
                      </button>
                      <p>The current request may finish.</p>
                    </>
                  ) : (
                    <Link
                      className="lab-button small mt-3"
                      href={`/evaluations?run=${encodeURIComponent(job.run_id)}`}
                    >
                      Inspect available results
                      <Icon name="arrow" size={14} />
                    </Link>
                  )}
                </section>
              )}
            </aside>
          )}
        </div>
      )}
    </>
  );
}
