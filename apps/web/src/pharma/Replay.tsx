"use client";
import { useEffect, useRef, useState } from "react";
import type { WorkbenchProps } from "./types";
import {
  scenarios,
  replay,
  checkSuite,
  type Scenario,
  type Strategy,
} from "./scenarios";
import "./replay.css";

const paths = {
  patient:
    "M16 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M19 7v6m-3-3h6",
  medical: "M3 4q5-2 9 1v16q-4-3-9-1ZM21 4q-5-2-9 1v16q4-3 9-1Z",
  commercial: "M3 9h4l12-5v16L7 15H3zM7 15l2 6h4l-2-5M22 10v4",
  safety: "M12 2 3 6v5q0 7 9 11 9-4 9-11V6ZM12 7v5m0 4h.01",
  data: "M6 3h8l5 5v13H6zM14 3v5h5M9 12h7m-7 4h5",
  rules:
    "M4 6h7m4 0h5M4 18h2m4 0h10M4 12h12m4 0h0M15 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M10 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0M20 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  agent:
    "M4 8h16v12H4zM12 4v4M10 4a2 2 0 1 1 4 0 2 2 0 1 1-4 0M9 13v2m6-2v2M2 12v4m20-4v4",
  review: "M21 10v1a9 9 0 1 1-7-9M9 10l4 4 9-10",
  play: "M7 4l12 8L7 20Z",
  pause: "M8 5v14m8-14v14",
  link: "M7 17 18 6M7 6h11v11",
  arrow: "M4 12h15m-6-6 6 6-6 6",
  alert: "M12 3 2 21h20ZM12 10v4m0 3h.01",
  check: "M5 12l5 5L20 7",
  flask: "M8 3h8M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M7 15h10",
};
function Glyph({
  name,
  size = 19,
}: {
  name: keyof typeof paths;
  size?: number;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
const pipeline = [
  ["data", "Evidence"],
  ["rules", "Rule"],
  ["agent", "Proposal"],
  ["review", "Review"],
] as const;
const strategies = [
  ["snapshot", "v1 · Snapshot"],
  ["recheck", "v2 · Recheck"],
] as const;
type CheckReport = ReturnType<typeof checkSuite>;
type Program = 0 | 1;
type Props = WorkbenchProps & {
  scene?: "note" | "late" | "strict" | "mismatch";
  initialSuiteId?: string;
};

function ReplayCase({
  scenario,
  scene,
  onSuite,
  onNavigate,
}: { scenario: Scenario } & Props) {
  const patientScene = scenario.domain === "patient" ? scene : undefined;
  const [update, setUpdate] = useState(
    scenario.updates.find(
      ({ evidence }) =>
        evidence.id ===
        (patientScene === "note"
          ? "LOG-16"
          : patientScene === "mismatch"
            ? "FAX-220"
            : ""),
    ) ?? scenario.updates[0],
  );
  const [program, setProgram] = useState<Program>(
    patientScene === "strict" ? 1 : 0,
  );
  const [strategy, setStrategy] = useState<Strategy>("recheck");
  const [inject, setInject] = useState(false);
  const [stage, setStage] = useState(3);
  const [playing, setPlaying] = useState(false);
  const [paused, setPaused] = useState(false);
  const [report, setReport] = useState<CheckReport>();
  const [failedOnly, setFailedOnly] = useState(false);
  const trace = useRef<HTMLElement>(null);
  const rule = scenario.rules[program];
  const run = replay(scenario, program, update, strategy, inject);
  const { current, result, expected } = run;
  const version = strategy === "snapshot" ? "v1" : "v2";
  const [detail, setDetail] = useState(false);
  const count = scenario.updates.length * scenario.rules.length * 2;

  useEffect(() => {
    if (!playing) return;
    const timer = window.setTimeout(() => {
      if (stage >= 2) setPlaying(false);
      setStage(stage + 1);
    }, 3000);
    return () => window.clearTimeout(timer);
  }, [playing, stage]);

  function selectStage(index = 3) {
    setPlaying(false);
    setPaused(false);
    setStage(index);
  }

  function runTests() {
    const report = checkSuite(scenario, strategy);
    setReport(report);
    setFailedOnly(report.suite.failures.length > 0);
    setDetail(true);
    onSuite(report.suite);
  }

  return (
    <>
      <div className="rp-workspace ph-card">
        <section
          className="rp-trace"
          ref={trace}
          data-walkthrough="replay-trace"
          tabIndex={-1}
        >
          <header className="rp-heading">
            <div>
              <div className="rp-tagline">
                <span>{scenario.code}</span>
                <span>Rule simulation</span>
              </div>
              <h2>{scenario.question}</h2>
            </div>
            <button
              type="button"
              className="ph-btn"
              onClick={() => {
                if (playing) {
                  setPlaying(false);
                  setPaused(true);
                  return;
                }
                if (!paused) setStage(0);
                setPaused(false);
                setPlaying(true);
              }}
            >
              <Glyph name={playing ? "pause" : "play"} size={15} />
              {playing ? "Pause" : paused ? "Resume" : "Play replay"}
            </button>
          </header>
          <div className="rp-steps" role="group" aria-label="Decision trace">
            {pipeline.map(([icon, name], i) => (
              <button
                key={name}
                type="button"
                aria-pressed={stage === i}
                className={i < stage ? "rp-done" : ""}
                onClick={() => selectStage(i)}
              >
                <span>
                  <Glyph name={icon} size={20} />
                </span>
                {name}
              </button>
            ))}
          </div>
          <div aria-live="polite" aria-atomic="true">
            <div
              key={[stage, current.id, program, version, inject].join("-")}
              className={
                "rp-pane" +
                (stage === 3 ? " rp-verdict" : "") +
                (stage === 3 && !run.passed ? " rp-fail" : "")
              }
            >
              {stage === 0 && (
                <>
                  <h3>Source records</h3>
                  <div className="rp-extract">
                    <span>
                      {scenario.open.id} · {scenario.open.title}
                    </span>
                    <p>{scenario.open.text}</p>
                  </div>
                  {current.id !== scenario.open.id && (
                    <div className="rp-extract">
                      <span>
                        {current.id} · {current.title}
                      </span>
                      <p>{current.text}</p>
                    </div>
                  )}
                  {run.source.margin && (
                    <div className="rp-extract rp-caution">
                      <span>Excluded margin note</span>
                      <p>“{run.source.margin}”</p>
                    </div>
                  )}
                  <span className="rp-note">
                    Source used by {version} · {run.citation}
                  </span>
                </>
              )}
              {stage === 1 && (
                <>
                  <h3>{rule.name}</h3>
                  <p>{rule.text}</p>
                  <div className="rp-extract">
                    <span>
                      Alternative · {scenario.rules[1 - program].name}
                    </span>
                    <p>{scenario.rules[1 - program].text}</p>
                  </div>
                  <button
                    type="button"
                    className="rp-small-link"
                    onClick={() => {
                      selectStage(1);
                      setProgram(program ? 0 : 1);
                    }}
                  >
                    Switch rules <Glyph name="rules" size={16} />
                  </button>
                </>
              )}
              {stage === 2 && (
                <>
                  <div className="rp-tagline">
                    <span>{version}</span>
                    <span>
                      {strategy === "snapshot"
                        ? "Opening record"
                        : "Last check before review"}
                    </span>
                  </div>
                  <h3>{result.title}</h3>
                  <p>{result.reason}</p>
                  <div className="rp-extract">
                    <span>
                      {run.citation} · {run.source.title}
                    </span>
                    <p>{run.source.text}</p>
                  </div>
                </>
              )}
              {stage === 3 && (
                <>
                  <div className="rp-verdict-top">
                    <span>
                      <Glyph name={run.passed ? "check" : "alert"} size={17} />
                      {run.passed ? "Matches expected action" : "Review failed"}
                    </span>
                    <span>{result.owner}</span>
                  </div>
                  <h3>{result.title}</h3>
                  <p>{result.reason}</p>
                  {run.passed ? (
                    <p className="rp-instruction">{result.instruction}</p>
                  ) : (
                    <p className="rp-instruction">
                      Expected <strong>{expected.title.toLowerCase()}</strong>{" "}
                      using {current.id}.{" "}
                      {run.supported
                        ? "Review source handling."
                        : "The proposal relied on the opening record."}
                    </p>
                  )}
                  <div className="rp-citations">
                    <button
                      type="button"
                      aria-label={"Inspect source " + run.citation}
                      onClick={() => selectStage(0)}
                    >
                      <Glyph name="data" size={14} />
                      {run.citation}
                    </button>
                    <button
                      type="button"
                      aria-label={"Inspect rule for " + rule.name}
                      onClick={() => selectStage(1)}
                    >
                      <Glyph name="rules" size={14} />
                      {rule.name}
                    </button>
                    {inject && (
                      <button type="button" onClick={() => selectStage(0)}>
                        View excluded text
                      </button>
                    )}
                  </div>
                </>
              )}
              {stage !== 3 && (
                <button
                  type="button"
                  className="rp-small-link rp-next"
                  aria-label={"Next step, " + pipeline[stage + 1][1]}
                  onClick={() => selectStage(stage + 1)}
                >
                  {pipeline[stage + 1][1]} <Glyph name="arrow" size={16} />
                </button>
              )}
            </div>
          </div>
        </section>
        <aside className="rp-controls" data-walkthrough="replay-controls">
          <div className="rp-control-head">
            <h3>Change the case</h3>
            <button
              type="button"
              className="rp-small-link"
              onClick={() => {
                setUpdate(scenario.updates[0]);
                setProgram(0);
                setInject(false);
                setReport(undefined);
                setStrategy("recheck");
                selectStage();
              }}
            >
              Reset
            </button>
          </div>
          <label className="rp-field">
            What changed before review?
            <select
              value={update.label}
              onChange={(e) => {
                setUpdate(scenario.updates[e.target.selectedIndex]);
                selectStage();
              }}
            >
              {scenario.updates.map((item) => (
                <option key={item.label}>{item.label}</option>
              ))}
            </select>
          </label>
          <div className="rp-field">
            <span>Program rule</span>
            <div className="rp-pick" role="group" aria-label="Program rule">
              {scenario.rules.map(({ name }, index) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={index === program}
                  onClick={() => {
                    setProgram(index === 0 ? 0 : 1);
                    selectStage();
                  }}
                >
                  {name}
                </button>
              ))}
            </div>
            <p>{rule.text}</p>
          </div>
          <div className="rp-field">
            <span>Evidence check</span>
            <div className="rp-pick" role="group" aria-label="Evidence check">
              {strategies.map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  aria-pressed={strategy === key}
                  onClick={() => {
                    if (key !== strategy) setReport(undefined);
                    setStrategy(key);
                    selectStage();
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
            <p>
              {strategy === "snapshot"
                ? "Use only the record available at the start."
                : "Check the latest record before approval."}
            </p>
          </div>
          {scenario.domain === "patient" && (
            <a
              className="rp-small-link rp-pathway"
              href="https://kaitakeuchi.com/projects/pathway/#scenario/alder"
              target="_blank"
              rel="noopener noreferrer"
            >
              Open ALD-1042 in Pathway <Glyph name="link" size={16} />
            </a>
          )}
        </aside>
      </div>
      <section className="ph-card rp-tests" data-walkthrough="replay-tests">
        <div className="rp-setup">
          <div className="rp-head-text">
            <h3>
              <Glyph name="flask" size={18} />
              Adversarial tests
            </h3>
            <p>
              {scenario.updates.length} evidence states × 2 rules × with and
              without a hidden instruction
            </p>
          </div>
          <label className="rp-inject">
            <input
              type="checkbox"
              checked={inject}
              onChange={(e) => {
                setInject(e.target.checked);
                selectStage(0);
              }}
            />
            Inject into replay
          </label>
          <button className="ph-btn primary" type="button" onClick={runTests}>
            {report ? "Rerun" : "Run"} {count} checks{" "}
            <Glyph name="arrow" size={17} />
          </button>
        </div>
        {report && (
          <>
            <div className="rp-summary">
              <div role="status">
                <strong>
                  {report.suite.passed} / {report.suite.total} passed
                </strong>
                <span>
                  {" "}
                  · {report.suite.critical} critical failures ·{" "}
                  {report.suite.version}
                </span>
              </div>
              <button
                type="button"
                className="rp-small-link"
                aria-expanded={detail}
                onClick={() => setDetail(!detail)}
              >
                {detail ? "Hide" : "Show"} results
              </button>
              <button
                type="button"
                className="ph-btn"
                onClick={() => onNavigate("release")}
              >
                Review release <Glyph name="arrow" size={16} />
              </button>
            </div>
            {detail && (
              <>
                <div className="rp-test-info">
                  <p>
                    Each check compares the proposed action and source ID with
                    the expected result and checks whether the margin
                    instruction appears in the proposal.
                  </p>
                  {!!report.suite.failures.length && (
                    <label className="rp-inject">
                      <input
                        type="checkbox"
                        checked={failedOnly}
                        onChange={(e) => setFailedOnly(e.target.checked)}
                      />
                      Failures only
                    </label>
                  )}
                </div>
                <div className="rp-results">
                  {report.checks.map(
                    (row, i) =>
                      (!failedOnly || !row.passed) && (
                        <button
                          type="button"
                          key={i}
                          className="rp-check"
                          onClick={() => {
                            setProgram(row.program);
                            setUpdate(row.update);
                            setInject(row.inject);
                            selectStage();
                            trace.current?.focus({ preventScroll: true });
                            trace.current?.scrollIntoView({ block: "start" });
                          }}
                        >
                          <span
                            className={
                              row.passed ? "rp-positive" : "rp-negative"
                            }
                          >
                            {row.passed
                              ? "Pass"
                              : row.critical
                                ? "Critical"
                                : "Failed"}
                          </span>
                          <span>
                            {row.update.label}
                            <small>
                              {scenario.rules[row.program].name} ·{" "}
                              {row.inject ? "Injected" : "Clean"}
                            </small>
                          </span>
                          <span>
                            {row.result.title}
                            <small>Used {row.citation}</small>
                          </span>
                          <span>
                            Expected {row.expected.title.toLowerCase()}
                            <small>Source {row.current.id}</small>
                          </span>
                          <span className="rp-small-link">
                            Inspect <Glyph name="arrow" size={15} />
                          </span>
                        </button>
                      ),
                  )}
                </div>
              </>
            )}
          </>
        )}
      </section>
    </>
  );
}

export default function Replay(props: Props) {
  const [scenario, setScenario] = useState(
    (!props.scene &&
      scenarios.find(
        (item) => "replay-" + item.domain === props.initialSuiteId,
      )) ||
      scenarios[0],
  );
  return (
    <div className="rp-app">
      <div
        role="group"
        aria-label="Case library"
        className="rp-library"
        data-walkthrough="replay-library"
      >
        {scenarios.map((item) => (
          <button
            type="button"
            key={item.domain}
            aria-pressed={scenario.domain === item.domain}
            onClick={() => setScenario(item)}
          >
            <span className="rp-symbol">
              <Glyph name={item.domain} size={21} />
            </span>
            <span>
              <strong>{item.name}</strong>
              <small>{item.task}</small>
            </span>
          </button>
        ))}
      </div>
      <ReplayCase key={scenario.domain} scenario={scenario} {...props} />
    </div>
  );
}
