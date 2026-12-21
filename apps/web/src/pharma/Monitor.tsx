"use client";

import { useState, useSyncExternalStore } from "react";
import {
  browserStore,
  metrics,
  metricKeys,
  monitorChecks,
  rate,
  timeline,
  versions,
  weeklyVolume,
  type Metric,
  type Stage,
  type Week,
} from "./economics";
import type { WorkbenchProps } from "./types";
import "./economics.css";

const stages = browserStore("pharma:monitor:v1", "sessionStorage");
const first = () => null;
const pct = (count: number) => rate(count).toFixed(1) + "%";
function marker(week: number) {
  if (week === 5) return "Candidate activated";
  if (week === 9) return "Late files arrive";
  if (week === 11) return "Rollback";
  return "";
}

function Trend({
  rows,
  metric,
  selected,
  onSelect,
}: {
  rows: Week[];
  metric: Metric;
  selected: Week;
  onSelect: (n: number) => void;
}) {
  const { limit, label } = metrics[metric];
  const peak = Math.max(
    limit,
    ...rows.flatMap((w) => [rate(w.prior[metric]), rate(w.candidate[metric])]),
  );
  const max = peak < 0.5 ? 0.5 : Math.ceil(peak * 1.12);
  const x = (week: number) => (100 * (week - 0.5)) / rows.length;
  const y = (value: number) => 100 - (value / max) * 100;
  function line(version: keyof typeof versions) {
    return rows
      .map((w) => x(w.week) + "," + y(rate(w[version][metric])))
      .join(" ");
  }
  return (
    <>
      <div className="econ-legend">
        <span>v1.4</span>
        <span>v1.5</span>
        <span>Limit {limit}%</span>
      </div>
      <div
        className="econ-chart"
        role="group"
        aria-label={label + " by week. Select a week to compare versions."}
      >
        {[0, max / 2, max].map((tick) => (
          <span
            key={tick}
            className="econ-gridline"
            aria-hidden="true"
            style={{ top: y(tick) + "%" }}
          >
            <span>{tick}%</span>
          </span>
        ))}
        <div
          className="econ-highlight"
          style={{
            width: 100 / rows.length + "%",
            left: ((selected.week - 1) * 100) / rows.length + "%",
          }}
        />
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <line
            x1="0"
            x2="100"
            y1={y(limit)}
            y2={y(limit)}
            stroke="#b45328"
            strokeWidth={1.5}
            strokeDasharray="3 4"
            vectorEffect="non-scaling-stroke"
          />
          <polyline
            points={line("prior")}
            stroke="#6569a0"
            strokeWidth={2}
            strokeDasharray="6 5"
            vectorEffect="non-scaling-stroke"
            fill="none"
          />
          <polyline
            points={line("candidate")}
            stroke="#10675f"
            strokeWidth={2.6}
            vectorEffect="non-scaling-stroke"
            fill="none"
          />
        </svg>
        {rows.map((w) => (
          <button
            key={w.week}
            type="button"
            style={{
              width: 100 / rows.length + "%",
              left: ((w.week - 1) * 100) / rows.length + "%",
            }}
            onClick={() => onSelect(w.week)}
            aria-pressed={w.week === selected.week}
            aria-label={
              "Week " +
              w.week +
              " · v1.4 " +
              pct(w.prior[metric]) +
              " · v1.5 " +
              pct(w.candidate[metric])
            }
          >
            <span className="econ-week">{w.week}</span>
            <span
              className="econ-dot econ-prior"
              style={{ top: y(rate(w.prior[metric])) + "%" }}
            />
            <span
              className="econ-dot"
              style={{ top: y(rate(w.candidate[metric])) + "%" }}
            />
          </button>
        ))}
      </div>
      <div className="econ-weekly" aria-live="polite">
        <div>
          <strong>
            Week {selected.week}
            {marker(selected.week) ? " · " + marker(selected.week) : ""}
          </strong>
          <p>
            {versions[selected.active]} active · {weeklyVolume} cases per
            version
          </p>
        </div>
        <div>
          <span>v1.4</span>
          <strong>{pct(selected.prior[metric])}</strong>
        </div>
        <div>
          <span>v1.5</span>
          <strong>{pct(selected.candidate[metric])}</strong>
        </div>
      </div>
    </>
  );
}

export default function Monitor({
  onSuite,
  onNavigate,
  tour = false,
}: WorkbenchProps & { tour?: boolean }) {
  const saved = useSyncExternalStore(stages.subscribe, stages.read, first);
  const stage: Stage = tour
    ? "incident"
    : saved === "incident" || saved === "rollback"
      ? saved
      : "healthy";
  const [metric, setMetric] = useState<Metric>("repeats");
  const [week, setWeek] = useState<number | null>(null);
  const rows = timeline(stage);
  const latest = rows[rows.length - 1];
  const selected = rows.find((w) => w.week === week) ?? latest;
  const gate = monitorChecks(latest);
  function advance(next: Stage) {
    stages.write(next);
    setMetric("repeats");
    setWeek(null);
  }
  return (
    <div className="econ-root">
      <div className="econ-grid econ-monitor">
        <section className="ph-card econ-box" data-walkthrough="monitor-trend">
          <div className="econ-line">
            <h2>Office outreach</h2>
            <span className="ph-chip">Simulation</span>
          </div>
          <div className="econ-line econ-select">
            <select
              aria-label="Trend metric"
              value={metric}
              onChange={(event) =>
                setMetric(event.currentTarget.value as Metric)
              }
            >
              {metricKeys.map((key) => (
                <option key={key} value={key}>
                  {metrics[key].label}
                </option>
              ))}
            </select>
            <span className="ph-muted">Weekly share of cases</span>
          </div>
          <Trend
            rows={rows}
            metric={metric}
            selected={selected}
            onSelect={setWeek}
          />
        </section>

        <section
          className="ph-card econ-box econ-control"
          data-walkthrough="monitor-controls"
        >
          <div className="econ-line">
            <h2>Active release</h2>
            <span className="ph-muted">Week {latest.week}</span>
          </div>
          <div
            role="status"
            className={"econ-status " + (gate.critical ? "econ-alert" : "")}
          >
            <strong>
              {gate.version} ·{" "}
              {stage === "incident"
                ? "Critical alert"
                : stage === "rollback"
                  ? "Rollback complete"
                  : "Within limits"}
            </strong>
            <p>
              {stage === "healthy"
                ? "The candidate has handled outreach since week 5. Test how it handles records that arrive after drafting."
                : stage === "incident"
                  ? "v1.5 skipped the final file check. It proposed repeat requests and missed one patient ID conflict this week. Pause outreach and review affected drafts."
                  : "v1.4 checks the latest file before approval. v1.5 remains on hold in parallel testing."}
            </p>
          </div>
          <div className="econ-checks">
            {metricKeys.map((key) => {
              const count = latest.deployed[key];
              const failed = rate(count) > metrics[key].limit;
              return (
                <button
                  key={key}
                  aria-pressed={metric === key}
                  onClick={() => {
                    setMetric(key);
                    setWeek(null);
                  }}
                >
                  <span>{metrics[key].label}</span>
                  <strong className={failed ? "econ-loss" : "econ-gain"}>
                    {pct(count)} · {failed ? "Fail" : "Pass"}
                  </strong>
                </button>
              );
            })}
          </div>
          {stage === "healthy" ? (
            <button
              className="ph-btn primary"
              onClick={() => advance("incident")}
            >
              Introduce regression
            </button>
          ) : stage === "incident" ? (
            <button
              className="ph-btn primary"
              onClick={() => advance("rollback")}
            >
              Roll back to v1.4
            </button>
          ) : (
            <button
              className="ph-btn primary"
              onClick={() => advance("healthy")}
            >
              Restart simulation
            </button>
          )}
          <button
            className="ph-btn"
            onClick={() => {
              onSuite(gate);
              onNavigate("release");
            }}
          >
            Send to release review
          </button>
          <p className="ph-muted">
            Sends {gate.passed} of {gate.total} checks passing for{" "}
            {gate.version} in week {latest.week}.
          </p>
        </section>
      </div>

      <section className="ph-card econ-box">
        <div className="econ-line">
          <h3>Week {selected.week} comparison</h3>
          <span className="ph-muted">Same 500 cases · one run per version</span>
        </div>
        <table className="econ-table">
          <thead>
            <tr>
              <th scope="col">Check</th>
              <th scope="col">Limit</th>
              <th scope="col">v1.4</th>
              <th scope="col">v1.5</th>
            </tr>
          </thead>
          <tbody>
            {metricKeys.map((key) => (
              <tr key={key}>
                <th scope="row">{metrics[key].label}</th>
                <td>{metrics[key].limit}%</td>
                {(["prior", "candidate"] as const).map((v) => {
                  const count = selected[v][key];
                  const failed = rate(count) > metrics[key].limit;
                  return (
                    <td key={v} className={failed ? "econ-loss" : ""}>
                      {count} <span>({pct(count)})</span>
                      {failed ? " ↑" : ""}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="ph-muted">
          Rates use all weekly cases. Zero tolerance applies to missed identity
          conflicts and escalations.
        </p>
      </section>
    </div>
  );
}
