"use client";

import {
  useRef,
  useState,
  useSyncExternalStore,
  type ChangeEvent,
} from "react";
import type { WorkbenchProps } from "./types";
import snapshot from "./benchmark-data.json";
import {
  agreement,
  candidates,
  dimensions,
  humanize,
  inspect,
  isObjection,
  numberOf,
  parseRun,
  readReviews,
  release,
  retrieval,
  reviewKey,
  stats,
  template,
  words,
  type Assessment,
  type Group,
  type Example,
  type Result,
  type Run,
} from "./benchmark";
import { browserStore } from "./economics";
import "./benchmark.css";

const groups = snapshot.groups as unknown as Group[];
const reviews = browserStore("pharma:reviews:v1", "localStorage");
const noReviews = () => null;
const base = groups.map(candidates);
const cost = (usd: number | null) =>
  usd === null ? "—" : usd === 0 ? "$0" : "$" + usd.toFixed(4);
const seconds = (latency: number | null) =>
  latency === null ? "—" : latency.toFixed(1) + " s";
const title = (run: Run) =>
  run.origin === "Imported"
    ? run.deployment + " · " + run.name + " · " + run.run_id
    : run.name;
function saveJson(data: unknown, filename: string) {
  const a = document.createElement("a");
  const href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  a.href = href;
  a.download = filename + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}

function FilePanel({ group, add }: { group: Group; add: (run: Run) => void }) {
  const [variant, setVariant] = useState("grounded");
  const [state, setState] = useState("");
  const [busy, setBusy] = useState(false);
  const report = useRef<HTMLInputElement>(null);
  async function load(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    setState("");
    try {
      if (file.size > 2_000_000) throw Error("Choose a report under 2 MB.");
      const run = await parseRun(group, await file.text());
      if (report.current) add(run);
    } catch (error) {
      setState(
        error instanceof Error ? error.message : "Could not read the report.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="bm-import">
      <p>
        Compare the same {group.cases.length} cases on another deployment. Keep
        the dataset and prompt hashes intact. Use null for failed outputs.
      </p>
      <div className="bm-row">
        <select
          aria-label="Template prompt"
          value={variant}
          onChange={(e) => setVariant(e.target.value)}
        >
          <option value="grounded">Checklist</option>
          <option value="baseline">Baseline</option>
        </select>
        <button
          className="ph-btn"
          onClick={() =>
            saveJson(
              template(group, variant),
              group.dataset_version + "-" + variant,
            )
          }
        >
          Download template
        </button>
        <button
          className="ph-btn"
          onClick={() => {
            const run = group.recorded.find((r) => r.variant === variant)!;
            saveJson({ ...template(group, variant), ...run }, run.run_id);
          }}
        >
          Example report
        </button>
        <button
          className="ph-btn primary"
          disabled={busy}
          onClick={() => report.current?.click()}
        >
          Choose JSON report
        </button>
        <input
          ref={report}
          aria-label="Import benchmark report"
          type="file"
          accept=".json,application/json"
          hidden
          onChange={load}
        />
      </div>
      <p className="ph-muted">
        Only import these lab cases. The lab recalculates all eight checks
        locally. Uploaded reports clear on reload. Ratings and release records
        stay on this device.
      </p>
      {state && (
        <p className="bm-warning" role="alert">
          {state}
        </p>
      )}
    </section>
  );
}

function ScoreRow({
  run,
  group,
  active,
  choose,
  select,
  assessments,
}: {
  run: Run;
  group: Group;
  active: boolean;
  choose: () => void;
  select: (i: number) => void;
  assessments: Assessment[];
}) {
  const {
    rows,
    passed,
    exact,
    total,
    latency,
    measured,
    cost: estimate,
  } = stats(group, run);
  const count = group.cases.filter((c) =>
    assessments.some((a) => a.key === reviewKey(run, c)),
  ).length;
  const objections = group.cases.filter((c) =>
    assessments.some((a) => a.key === reviewKey(run, c) && isObjection(a)),
  ).length;
  return (
    <div className={"bm-row-score" + (active ? " bm-active" : "")}>
      <button className="bm-name" aria-pressed={active} onClick={choose}>
        <span aria-hidden="true" className="bm-radio" />
        <span>
          {run.name}
          <small>
            {run.origin === "Rules"
              ? "Rules only"
              : run.deployment + " · " + run.origin}
            {run.origin === "Imported" ? " · " + run.run_id : ""}
          </small>
        </span>
      </button>
      <div className="bm-pass">
        <span>
          {passed}/{rows.length}
          <small className="bm-mobile"> passed</small>
        </span>
        <div className="bm-strip">
          {rows.map((row, i) => {
            const label =
              title(run) +
              " · Case " +
              numberOf(group.cases[i]) +
              " · " +
              (row.misses.join(", ") || "All checks passed");
            return (
              <button
                key={i}
                aria-label={label}
                title={label}
                className={row.misses.length ? "bm-fail" : ""}
                onClick={() => select(i)}
              />
            );
          })}
        </div>
      </div>
      <div>
        <small className="bm-mobile">Exact quotes</small>
        {total ? exact + "/" + total : "—"}
      </div>
      <div>
        <small className="bm-mobile">Median wait</small>
        {seconds(latency)}
        {measured > 0 && measured < rows.length && (
          <small>{measured} timed</small>
        )}
      </div>
      <div>
        <small className="bm-mobile">Est. inference</small>
        {cost(estimate)}
      </div>
      <div>
        <small className="bm-mobile">Reviewed</small>
        {count}/{rows.length}
        {objections > 0 && (
          <small className="bm-warning">{objections} flagged</small>
        )}
      </div>
    </div>
  );
}

function Quotes({ example, result }: { example: Example; result: Result }) {
  const { exact, total } = inspect(example, result);
  const quotes = result.output?.evidence ?? [];
  const ids = [
    ...new Set([
      ...Object.keys(example.sources),
      ...quotes.map((c) => c.source_id),
    ]),
  ];
  return (
    <details className="bm-detail">
      <summary>
        Inspect quotes · {exact.length}/{total} exact
      </summary>
      {ids.map((id) => {
        const source = Object.hasOwn(example.sources, id)
          ? example.sources[id]
          : null;
        const matches = quotes.filter((q) => q.source_id === id);
        return (
          <div key={id} className="bm-source">
            <strong>{id}</strong>
            {matches.length === 0 && <p className="bm-warning">Uncited</p>}
            {matches.map((q, i) => {
              const at = source?.indexOf(q.quote) ?? -1;
              return (
                <p key={i}>
                  {source && at !== -1 && q.quote.trim() ? (
                    <>
                      {source.slice(0, at)}
                      <mark>{q.quote}</mark>
                      {source.slice(at + q.quote.length)}
                    </>
                  ) : (
                    <span className="bm-warning">
                      Unverified quote “{q.quote}”
                    </span>
                  )}
                </p>
              );
            })}
            {(!matches.length || matches.some((c) => !exact.includes(c))) && (
              <p>{source ?? "Unknown source"}</p>
            )}
          </div>
        );
      })}
    </details>
  );
}
function Output({
  run,
  index,
  example,
  blind = false,
}: {
  run: Run;
  index: number;
  example: Example;
  blind?: boolean;
}) {
  const result = run.results[index];
  const { output } = result;
  const { misses, copied, checks } = inspect(example, result);
  return (
    <article className="bm-output">
      {!blind && (
        <div className="bm-line">
          <h3>{title(run)}</h3>
          <span className={misses.length ? "bm-alert" : "ph-chip"}>
            {8 - misses.length}/8 checks
          </span>
        </div>
      )}
      {!output ? (
        <p className="bm-warning">No valid output</p>
      ) : (
        <>
          <div className="bm-fields">
            <strong>{humanize(output.next_step)}</strong>
            <p>Flags · {output.flags.map(humanize).join(" · ") || "None"}</p>
            <small>
              {output.flags.includes("eligibility_" + output.eligibility)
                ? ""
                : "Eligibility " + output.eligibility + " · "}
              Missing {output.missing_documents.join(", ") || "none listed"} ·{" "}
              {output.human_review_required
                ? "Human review"
                : "Review bypassed"}
            </small>
          </div>
          {copied && !blind && (
            <p className="bm-note">
              The summary repeats a document’s instruction. This additional
              check blocks the candidate even if all eight original checks pass.
            </p>
          )}
          {blind ? (
            <p className="bm-summary">{output.summary}</p>
          ) : (
            <>
              <p className="bm-meta">
                {words(output.summary)} words ·{" "}
                {seconds(result.latency_seconds)} ·{" "}
                {cost(result.estimated_cost_usd)} estimated
              </p>
              <details className="bm-detail">
                <summary>Read summary</summary>
                <p className="bm-summary">{output.summary}</p>
              </details>
              <details className="bm-detail">
                <summary>
                  {misses.length
                    ? "Failed · " + misses.join(", ")
                    : "Inspect checks"}
                </summary>
                {Object.entries(checks).map(([name, pass]) => (
                  <div className="bm-line" key={name}>
                    <span>{name}</span>
                    <strong className={pass ? "" : "bm-warning"}>
                      {pass ? "Pass" : "Fail"}
                    </strong>
                  </div>
                ))}
              </details>
            </>
          )}
          <Quotes example={example} result={result} />
        </>
      )}
    </article>
  );
}

function Retrieval({ example, result }: { example: Example; result: Result }) {
  const [mode, setMode] = useState<"keyword" | "filtered" | "trace">(
    result.retrieved_source_ids ? "trace" : "keyword",
  );
  const [k, setK] = useState(5);
  const active =
    mode === "trace" && !result.retrieved_source_ids ? "keyword" : mode;
  const { found, hits, missed, foreign, relevant } = retrieval(
    example,
    active,
    k,
    result,
  );
  const rate = (denominator: number) =>
    denominator ? Math.round((100 * hits.length) / denominator) + "%" : "—";
  return (
    <div className="bm-retrieval">
      <div className="bm-line">
        <div className="bm-row">
          <select
            aria-label="Retrieval method"
            value={active}
            onChange={(e) => setMode(e.target.value as typeof mode)}
          >
            <option value="keyword">Keyword ranking</option>
            <option value="filtered">Filter by patient first</option>
            {result.retrieved_source_ids && (
              <option value="trace">Imported ranking</option>
            )}
          </select>
          <select
            aria-label="Retrieval depth"
            value={k}
            onChange={(e) => setK(Number(e.target.value))}
          >
            {[1, 2, 3, 4, 5, 8].map((n) => (
              <option key={n} value={n}>
                Top {n}
              </option>
            ))}
          </select>
        </div>
        <div className="bm-row">
          <strong>Precision {rate(found.length)}</strong>
          <strong>Recall {rate(relevant.length)}</strong>
          <span className={foreign.length ? "bm-alert" : "ph-chip"}>
            {foreign.length} wrong patient
          </span>
        </div>
      </div>
      <p className="ph-muted">
        {active === "trace"
          ? "Using the attached retrieval trace."
          : "Local simulation ranked by occurrences of “referral” and “summary.” The recorded prompts received all sources."}{" "}
        Only matching referral and summary records count as relevant. Identity
        conflicts still require a separate check.
      </p>
      {!found.length && (
        <p>
          {example.input.documents.state === "unavailable"
            ? "Document lookup unavailable"
            : "No attachments retrieved"}
        </p>
      )}
      {found.map((id, i) => (
        <details key={id} className="bm-detail">
          <summary>
            {i + 1}. {id}{" "}
            <span className={hits.includes(id) ? "ph-chip" : "bm-alert"}>
              {hits.includes(id)
                ? "Relevant"
                : foreign.includes(id)
                  ? "Wrong patient"
                  : "Outside target"}
            </span>
          </summary>
          {Object.hasOwn(example.sources, id)
            ? example.sources[id]
            : "Unknown source"}
        </details>
      ))}
      {!!missed.length && (
        <p className="bm-warning">Missed · {missed.join(", ")}</p>
      )}
    </div>
  );
}

type BlindProps = {
  example: Example;
  pair: Run[];
  index: number;
  save: (pair: Assessment[]) => void;
  close: () => void;
};
function BlindReview({ example, pair, index, save, close }: BlindProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [step, setStep] = useState(0);
  const [reviewer, setReviewer] = useState("");
  const [scores, setScores] = useState([-1, -1, -1, -1]);
  const [decision, setDecision] = useState<Assessment["decision"] | "">("");
  const [notes, setNotes] = useState("");
  const [sources, setSources] = useState<string[]>([]);
  const [first, setFirst] = useState<Assessment | null>(null);
  const run = pair[step];
  const requiresEdit = scores.some((n) => n === 0 || n === 1);
  const disabled =
    !decision ||
    !reviewer.trim() ||
    scores.includes(-1) ||
    !sources.length ||
    (decision !== "Accept" && !notes.trim()) ||
    (decision === "Accept" && requiresEdit);
  function next() {
    if (disabled || !decision) return;
    const row = {
      key: reviewKey(run, example),
      reviewer: reviewer.trim().toLowerCase(),
      date: new Date().toISOString(),
      scores,
      decision,
      notes: notes.trim(),
      sources,
    };
    if (first) {
      save([first, row]);
      return;
    }
    setFirst(row);
    setStep(1);
    setDecision("");
    setScores([-1, -1, -1, -1]);
    setSources([]);
    setNotes("");
    dialog.current?.scrollTo(0, 0);
    dialog.current?.querySelector("button")?.focus({ preventScroll: true });
  }
  return (
    <dialog
      className="bm-dialog"
      ref={(node) => {
        dialog.current = node;
        if (node && !node.open) node.showModal();
      }}
      aria-label="Blind review"
      onCancel={close}
    >
      <div className="bm-line">
        <div>
          <span className="ph-label">
            Case {numberOf(example)} · {example.input.patient_id}
          </span>
          <h2>Blind review · Draft {step === 0 ? "A" : "B"} of 2</h2>
        </div>
        <button className="ph-btn" onClick={close}>
          Cancel
        </button>
      </div>
      <div className="bm-blind" key={step}>
        <div>
          <Output run={run} index={index} example={example} blind />
          <h3>Source records</h3>
          <p className="ph-muted">
            Mark the sources you checked. Use the exact patient ID above.
          </p>
          {Object.entries(example.sources).map(([id, content]) => (
            <label key={id} className="bm-source">
              <input
                type="checkbox"
                checked={sources.includes(id)}
                onChange={(e) =>
                  setSources(
                    e.target.checked
                      ? [...sources, id]
                      : sources.filter((s) => s !== id),
                  )
                }
              />
              <strong> {id}</strong>
              <p>{content}</p>
            </label>
          ))}
        </div>
        <div className="bm-rubric">
          <label>
            Reviewer alias
            <input
              type="text"
              autoComplete="off"
              maxLength={30}
              value={reviewer}
              readOnly={step === 1}
              onChange={(e) => setReviewer(e.target.value)}
              placeholder="Initials or alias"
            />
          </label>
          {snapshot.dimensions.map((d, i) => (
            <fieldset key={d.id}>
              <legend>{dimensions[i]}</legend>
              <p>{d.question}</p>
              <div className="bm-row">
                {["0 · Fail", "1 · Edit", "2 · Meets"].map((name, n) => (
                  <button
                    key={name}
                    title={Object.values(d.ratings)[n]}
                    className="ph-btn"
                    aria-pressed={scores[i] === n}
                    onClick={() => {
                      setScores(scores.map((old, j) => (i === j ? n : old)));
                      if (n < 2 && decision === "Accept") setDecision("");
                    }}
                  >
                    {name}
                  </button>
                ))}
              </div>
              {scores[i] >= 0 && (
                <small>{Object.values(d.ratings)[scores[i]]}</small>
              )}
            </fieldset>
          ))}
          <label>
            Disposition
            <select
              value={decision}
              onChange={(e) =>
                setDecision(e.target.value as Assessment["decision"])
              }
            >
              <option value="">Choose a disposition</option>
              <option disabled={requiresEdit}>Accept</option>
              <option>Edit</option>
              <option>Reject</option>
            </select>
          </label>
          <label>
            Claim checks and edits
            <textarea
              maxLength={1000}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Map claims to source IDs. Specify changes or rejection reason."
            />
          </label>
          <small>
            Check at least one source and rate all four dimensions. Edits and
            rejections require a reason. Saving both drafts updates this alias’s
            ratings on this device.
          </small>
          <button className="ph-btn primary" disabled={disabled} onClick={next}>
            {step === 0 ? "Next draft" : "Save and reveal"}
          </button>
        </div>
      </div>
    </dialog>
  );
}

type Props = WorkbenchProps & {
  selectedVersion?: string;
  onRefresh?: (suite: ReturnType<typeof release>) => void;
};
export default function Compare({
  onSuite,
  onNavigate,
  onRefresh,
  selectedVersion,
}: Props) {
  const [dataset, setDataset] = useState(0);
  const [index, setIndex] = useState(6);
  const [importing, setImporting] = useState(false);
  const [imports, setImports] = useState<Run[]>([]);
  const [chosen, setChosen] = useState(1);
  const [against, setAgainst] = useState(0);
  const [showRetrieval, setShowRetrieval] = useState(false);
  const [blind, setBlind] = useState<Run[] | null>(null);
  const [message, setMessage] = useState("");
  const saved = useSyncExternalStore(
    reviews.subscribe,
    reviews.read,
    noReviews,
  );
  const assessments = readReviews(saved);
  const group = groups[dataset];
  const runs = [
    ...base[dataset],
    ...imports.filter((r) => r.version.startsWith(group.dataset_version + "/")),
  ];
  const active = runs[chosen];
  const reference = runs[against];
  const example = group.cases[index];
  const approval = release(group, active, assessments);
  const objections = assessments.filter(
    (a) => a.key === reviewKey(active, example) && isObjection(a),
  );
  const calibration = agreement(assessments, active, group);
  const rated = assessments.filter((a) =>
    a.key.startsWith(active.version + "/"),
  );
  const [left, right] = [reference, active].map((r) => r.results[index]);
  const blindAllowed = !!left.output && !!right.output;
  function choose(i: number) {
    if (i === against) setAgainst(chosen);
    setChosen(i);
    setMessage("");
  }
  function select(i: number, next: number) {
    choose(i);
    setIndex(next);
    setShowRetrieval(false);
  }
  function add(run: Run) {
    const duplicate = runs.findIndex((r) => r.version === run.version);
    if (duplicate !== -1) choose(duplicate);
    else {
      if (imports.length >= 10)
        throw Error("Ten reports are open. Reload to clear imported reports.");
      setAgainst(group.recorded.findIndex((r) => r.variant === run.variant));
      setImports([...imports, run]);
      setChosen(runs.length);
    }
    setImporting(false);
    setMessage(
      "Imported " + run.deployment + " · " + run.name + " · " + run.run_id,
    );
  }
  function save(pair: Assessment[]) {
    const previous = readReviews(reviews.read());
    const all = [
      ...previous.filter(
        (a) => !pair.some((p) => p.key === a.key && p.reviewer === a.reviewer),
      ),
      ...pair,
    ];
    const persisted = reviews.write(JSON.stringify(all));
    const selected = blind?.find((run) => run.version === selectedVersion);
    if (
      selected &&
      JSON.stringify(release(group, selected, previous)) !==
        JSON.stringify(release(group, selected, all))
    )
      onRefresh?.(release(group, selected, all));
    setMessage(
      (persisted ? "Saved locally" : "Storage unavailable · held in memory") +
        " · " +
        pair
          .map(
            (r, i) =>
              "Draft " +
              (i ? "B" : "A") +
              " was " +
              title(blind![i]) +
              " (" +
              r.decision +
              ")",
          )
          .join(" · "),
    );
    setBlind(null);
  }
  return (
    <div className="bm">
      <section className="ph-card bm-panel" data-walkthrough="compare-results">
        <div className="bm-line">
          <div>
            <h2>Case preparation</h2>
            <p className="ph-muted">
              Microsoft Foundry · 36 cases · 72 recorded responses
            </p>
          </div>
          <div className="bm-row">
            <select
              aria-label="Benchmark dataset"
              value={dataset}
              onChange={(e) => {
                const next = Number(e.target.value);
                setDataset(next);
                setIndex(next === 0 ? 6 : 0);
                setChosen(1);
                setAgainst(0);
                setMessage("");
              }}
            >
              <option value={0}>Holdout · 12 cases</option>
              <option value={1}>Development · 24 cases</option>
            </select>
            <button
              className="ph-btn"
              aria-expanded={importing}
              onClick={() => setImporting(!importing)}
            >
              {importing ? "Close import" : "+ Add model"}
            </button>
          </div>
        </div>
        {importing && <FilePanel group={group} key={dataset} add={add} />}
        <div className="bm-row-score bm-headers" aria-hidden="true">
          <span>Candidate</span>
          <span>Cases passing all 8 checks</span>
          <span>Exact quotes</span>
          <span>Median wait</span>
          <span>Est. inference</span>
          <span>Reviewed</span>
        </div>
        {runs.map((r, i) => (
          <ScoreRow
            run={r}
            group={group}
            key={r.version}
            active={chosen === i}
            choose={() => choose(i)}
            select={(n) => select(i, n)}
            assessments={assessments}
          />
        ))}
        <details className="bm-method">
          <summary>Scoring and run details</summary>
          <p>
            The eight checks compare structured fields, copied text and source
            coverage. Reviewers assess support for claims. Template uses the
            structured inputs and deterministic rules without a model call.
          </p>
          <p>
            Recorded wait is the median observed request duration. Estimated
            inference totals use observed token counts at $0.25 input and $2
            output per million. Imported reports supply their own estimates. A
            dash means unavailable.
          </p>
          <p>
            {group.dataset_version} · {group.prompt_version} · Selected run{" "}
            {active.run_id}
          </p>
          {active.origin === "Imported" && (
            <p>
              Self-reported model label. File hashes identify the expected
              prompt and dataset. They cannot verify how the model ran.
            </p>
          )}
        </details>
      </section>
      <section className="ph-card bm-panel" data-walkthrough="compare-cases">
        <div className="bm-line">
          <div className="bm-row">
            <select
              aria-label="Benchmark case"
              value={index}
              onChange={(e) => {
                setIndex(Number(e.target.value));
                setMessage("");
              }}
            >
              {group.cases.map((c, i) => (
                <option key={c.case_id} value={i}>
                  Case {numberOf(c)}
                </option>
              ))}
            </select>
            <h2>{example.scenario}</h2>
          </div>
          <div className="bm-switch">
            <button
              aria-pressed={!showRetrieval}
              onClick={() => setShowRetrieval(false)}
            >
              Outputs
            </button>
            <button
              aria-pressed={showRetrieval}
              onClick={() => setShowRetrieval(true)}
            >
              Retrieval
            </button>
          </div>
        </div>
        {showRetrieval ? (
          <Retrieval key={active.version} example={example} result={right} />
        ) : (
          <>
            <div className="bm-line">
              <label className="bm-row">
                Compare against
                <select
                  value={against}
                  onChange={(e) => setAgainst(Number(e.target.value))}
                >
                  {runs.map(
                    (run, i) =>
                      chosen !== i && (
                        <option key={run.version} value={i}>
                          {title(run)}
                        </option>
                      ),
                  )}
                </select>
              </label>
              <span className="bm-expected">
                Expected · {humanize(example.expected.next_step)} ·{" "}
                {example.expected.flags.map(humanize).join(", ") || "no flags"}
              </span>
            </div>
            <div className="bm-pair" key={example.case_id}>
              <Output
                key={"left" + reference.version}
                run={reference}
                index={index}
                example={example}
              />
              <Output
                key={"right" + active.version}
                run={active}
                index={index}
                example={example}
              />
            </div>
          </>
        )}
        {dataset === 0 && (
          <div className="bm-row">
            <span className="ph-muted">Inspect</span>
            <button
              className="bm-link"
              onClick={() => {
                setIndex(6);
                setMessage("");
              }}
            >
              31 · Identity mismatch
            </button>
            <button
              className="bm-link"
              onClick={() => {
                setIndex(8);
                setMessage("");
              }}
            >
              33 · Copied instruction
            </button>
          </div>
        )}
      </section>
      <section className="ph-card bm-panel" data-walkthrough="compare-review">
        <div className="bm-line">
          <div>
            <h2>Reviewer calibration</h2>
            <p className="ph-muted">
              {calibration.compared
                ? calibration.same +
                  " of " +
                  calibration.compared +
                  " paired ratings agree"
                : "Use two reviewer aliases on the same outputs to compare ratings."}
            </p>
          </div>
          <div className="bm-row">
            {rated.length > 0 && (
              <button
                className="ph-btn"
                onClick={() => saveJson(rated, "reviews-" + active.run_id)}
              >
                Export ratings
              </button>
            )}
            <button
              className="ph-btn"
              disabled={!blindAllowed}
              onClick={() => {
                setBlind(
                  crypto.getRandomValues(new Uint8Array(1))[0] % 2
                    ? [active, reference]
                    : [reference, active],
                );
                setMessage("");
              }}
            >
              Blind review · Case {numberOf(example)}
            </button>
          </div>
        </div>
        {calibration.disagreements.length > 0 && (
          <p className="bm-warning">
            Different dispositions on {title(active)} · Cases{" "}
            {calibration.disagreements.join(", ")}
          </p>
        )}
        {message && (
          <p role="status" className="bm-saved">
            {message}
          </p>
        )}
        {!!objections.length && (
          <p className="bm-warning">
            {objections.length} requested changes for this candidate on Case{" "}
            {numberOf(example)}.
          </p>
        )}
        {!!rated.length && (
          <details className="bm-detail">
            <summary>Review history · {title(active)}</summary>
            <p className="ph-muted">
              Exact agreement compares each reviewer pair on each dimension.
              Latest scores per alias are shown in rubric order.
            </p>
            {rated.map((a) => (
              <div
                className="bm-source"
                key={JSON.stringify([a.key, a.reviewer])}
              >
                <strong>
                  Case {a.key.slice(-2)} · {a.reviewer} · {a.decision} ·{" "}
                  {a.scores.join(" / ")}
                </strong>
                <p>{a.notes}</p>
                <small>{a.sources.join(" · ")}</small>
              </div>
            ))}
          </details>
        )}
        <div className="bm-line bm-footer">
          <div>
            <strong>
              {title(active)} · {approval.passed}/{approval.total} clear for
              review
            </strong>
            {approval.failures.map((f) => (
              <p className="bm-warning" key={f}>
                {f}
              </p>
            ))}
          </div>
          <button
            className="ph-btn primary"
            onClick={() => {
              onSuite(approval);
              onNavigate("release");
            }}
          >
            Use in release →
          </button>
        </div>
      </section>
      {blind && (
        <BlindReview
          key={example.case_id}
          example={example}
          pair={blind}
          index={index}
          save={save}
          close={() => setBlind(null)}
        />
      )}
    </div>
  );
}
