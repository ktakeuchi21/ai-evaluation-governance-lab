"use client";

import { useState, useSyncExternalStore } from "react";
import {
  browserStore,
  defaults,
  forecast,
  type Assumptions,
  type Scenario,
} from "./economics";
import "./economics.css";

const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const cash = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});
const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const groups = ["Workflow", "Follow-up", "Costs"] as const;
type Group = (typeof groups)[number];
type Field = {
  key: keyof Assumptions;
  label: string;
  min?: number;
  max: number;
  step?: number;
  unit?: string;
  currency?: boolean;
};

const fields: Record<Group, Field[]> = {
  Workflow: [
    { key: "volume", label: "Eligible cases / month", max: 50000, step: 100 },
    { key: "adoption", label: "AI adoption", max: 100, unit: "%" },
    {
      key: "manual",
      label: "Manual handling",
      max: 30,
      step: 0.5,
      unit: " min",
    },
    {
      key: "review",
      label: "AI-assisted review",
      max: 30,
      step: 0.5,
      unit: " min",
    },
    {
      key: "escalation",
      label: "Cases escalated after review",
      max: 100,
      unit: "%",
    },
    { key: "extra", label: "Extra time per escalation", max: 30, unit: " min" },
  ],
  "Follow-up": [
    { key: "patientBefore", label: "Patient calls · manual", max: 100 },
    { key: "patientAfter", label: "Patient calls · assisted", max: 100 },
    {
      key: "patientMinutes",
      label: "Time per patient call",
      max: 60,
      unit: " min",
    },
    { key: "officeBefore", label: "Office calls · manual", max: 100 },
    { key: "officeAfter", label: "Office calls · assisted", max: 100 },
    {
      key: "officeMinutes",
      label: "Time per office call",
      max: 60,
      unit: " min",
    },
    {
      key: "daysManual",
      label: "Resolution · manual",
      max: 30,
      step: 0.5,
      unit: " days",
    },
    {
      key: "daysAssisted",
      label: "Resolution · assisted",
      max: 30,
      step: 0.5,
      unit: " days",
    },
  ],
  Costs: [
    { key: "labor", label: "Staff cost / hour", max: 200, currency: true },
    {
      key: "inference",
      label: "AI cost / assisted case",
      max: 5,
      step: 0.01,
      currency: true,
    },
    {
      key: "monthly",
      label: "Monthly operating cost",
      max: 20000,
      step: 100,
      currency: true,
    },
    {
      key: "launch",
      label: "One-time launch cost",
      max: 500000,
      step: 1000,
      currency: true,
    },
  ],
};

const savedStore = browserStore("pharma:value:saved:v1", "localStorage");
const inputStore = browserStore("pharma:value:inputs:v1", "sessionStorage");
const empty = () => null;
const allFields = Object.values(fields).flat();
function validInputs(value: unknown): value is Assumptions {
  if (!value || typeof value !== "object") return false;
  return allFields.every(({ key, min = 0, max }) => {
    const n = (value as Assumptions)[key];
    return Number.isFinite(n) && n >= min && n <= max;
  });
}
function parse(snapshot: string | null): unknown {
  try {
    return snapshot ? JSON.parse(snapshot) : null;
  } catch {
    return null;
  }
}
function readSaved(snapshot: string | null): Scenario[] {
  const saved = parse(snapshot);
  return Array.isArray(saved)
    ? saved
        .filter(
          (s) =>
            typeof s?.name === "string" &&
            s.name.length <= 28 &&
            validInputs(s.inputs),
        )
        .slice(0, 4)
    : [];
}

function hourChange(value: number) {
  if (!value) return "No change";
  return number.format(Math.abs(value)) + (value > 0 ? " h saved" : " h added");
}

function TimeImpact({ inputs }: { inputs: Assumptions }) {
  const f = forecast(inputs);
  const rows = [
    ["Case managers", f.staff],
    ["Patients", f.patients],
    ["Provider offices", f.offices],
  ] as const;
  const peak = Math.max(1, ...rows.map(([, n]) => Math.abs(n)));
  const transferred = [
    f.patients < 0 ? "patients" : "",
    f.offices < 0 ? "provider offices" : "",
  ]
    .filter(Boolean)
    .join(" and ");
  return (
    <section className="econ-impact">
      <div className="econ-line">
        <h3>Who gets time back?</h3>
        <span className="ph-muted">{hourChange(f.totalHours)} overall</span>
      </div>
      <div className="econ-time">
        {rows.map(([label, n]) => (
          <div key={label} className="econ-hours">
            <span>{label}</span>
            <span className="econ-scale" aria-hidden="true">
              <span
                className={n < 0 ? "econ-minus" : ""}
                style={{ width: (Math.abs(n) / peak) * 50 + "%" }}
              />
            </span>
            <strong className={n < 0 ? "econ-loss" : "econ-gain"}>
              {hourChange(n)}
            </strong>
          </div>
        ))}
      </div>
      {f.days !== null && (
        <div className="econ-line econ-days">
          <span>Average time to resolution</span>
          <strong
            className={f.days > inputs.daysManual ? "econ-loss" : "econ-gain"}
          >
            {inputs.daysManual} → {number.format(f.days)} days
          </strong>
        </div>
      )}
      {transferred && (
        <p className="econ-notice">
          More follow-up for {transferred}. Check repeat calls before expanding.
        </p>
      )}
      <details>
        <summary>Calculation details</summary>
        <p>
          Assisted volume equals monthly cases × 12 × adoption. Each assisted
          case replaces manual handling with review time plus the expected
          escalation time. Other cases stay unchanged.
        </p>
        <p>
          Staff time × hourly cost gives capacity value. Year-one net subtracts
          AI usage, operating costs and launch costs. Return divides net value
          by those costs. Payback uses recurring monthly value after operating
          and AI costs.
        </p>
        <p>
          Patient and office hours count the change in calls per 100 assisted
          cases × call duration. These hours stay separate from the dollar
          estimate. Capacity value assumes all released staff time can be put to
          use.
        </p>
        <p>
          Average time to resolution blends the manual and assisted estimates
          using adoption. Set both estimates in Follow-up.
        </p>
      </details>
    </section>
  );
}

function Sensitivity({ inputs }: { inputs: Assumptions }) {
  const f = forecast(inputs);
  const changes = [
    {
      label: Math.min(10, inputs.adoption) + " points less adoption",
      adoption: Math.max(0, inputs.adoption - 10),
    },
    { label: "2 min longer review", review: inputs.review + 2 },
    {
      label: "5 more patient calls per 100",
      patientAfter: inputs.patientAfter + 5,
    },
    { label: "Double the AI unit cost", inference: inputs.inference * 2 },
  ];
  return (
    <section className="ph-card econ-box">
      <h3>What could change the outcome?</h3>
      <p className="ph-muted">Year-one changes, one assumption at a time</p>
      <div className="econ-sensitivity econ-column-labels">
        <span>Assumption</span>
        <span>Net value</span>
        <span>Time saved</span>
      </div>
      {changes.map(({ label, ...change }) => {
        const projected = forecast({ ...inputs, ...change });
        const net = projected.net - f.net;
        const hours = projected.totalHours - f.totalHours;
        return (
          <div className="econ-sensitivity" key={label}>
            <span>{label}</span>
            <strong className={net < 0 ? "econ-loss" : ""}>
              {cash.format(Math.round(net) || 0)}
            </strong>
            <strong className={hours < 0 ? "econ-loss" : ""}>
              {number.format(hours || 0)} h
            </strong>
          </div>
        );
      })}
    </section>
  );
}

export default function Value({ tour = false }: { tour?: boolean } = {}) {
  const [group, setGroup] = useState<Group>("Workflow");
  const [name, setName] = useState("");
  const [message, setMessage] = useState("");
  const current = parse(
    useSyncExternalStore(inputStore.subscribe, inputStore.read, empty),
  );
  const inputs = !tour && validInputs(current) ? current : defaults;
  const savedRaw = useSyncExternalStore(
    savedStore.subscribe,
    savedStore.read,
    empty,
  );
  const saved = tour ? [] : readSaved(savedRaw);
  const f = forecast(inputs);
  function edit(next: Assumptions, note = "") {
    inputStore.write(JSON.stringify(next));
    setMessage(note);
  }
  function save() {
    const title =
      name.trim() ||
      [1, 2, 3, 4]
        .map((i) => "Scenario " + i)
        .find((label) => !saved.some((s) => s.name === label));
    if (!title || saved.length >= 4) return;
    if (saved.some((s) => s.name === title)) {
      setMessage("Choose a different scenario name.");
      return;
    }
    const success = savedStore.write(
      JSON.stringify([...saved, { name: title, inputs }]),
    );
    setMessage(
      success
        ? title + " saved in this browser."
        : title + " saved for this visit only.",
    );
    setName("");
  }
  return (
    <div className="econ-root">
      <div className="econ-grid">
        <section className="ph-card econ-box" data-walkthrough="value-controls">
          <div className="econ-line">
            <h2>Assumptions</h2>
            <button
              className="econ-link"
              onClick={() => edit(defaults, "Defaults restored.")}
            >
              Reset
            </button>
          </div>
          <div className="econ-choice" role="group" aria-label="Assumptions">
            {groups.map((g) => (
              <button
                key={g}
                aria-pressed={group === g}
                onClick={() => setGroup(g)}
              >
                {g}
              </button>
            ))}
          </div>
          {group === "Follow-up" && (
            <p className="ph-muted">Call counts are per 100 cases.</p>
          )}
          <div className="econ-fields">
            {fields[group].map(
              ({ key, label, min = 0, max, step = 1, unit = "", currency }) => {
                const text =
                  (currency
                    ? key === "inference"
                      ? "$" + inputs[key].toFixed(2)
                      : cash.format(inputs[key])
                    : number.format(inputs[key])) + unit;
                return (
                  <label key={key}>
                    <span className="econ-line">
                      <span>{label}</span>
                      <strong>{text}</strong>
                    </span>
                    <input
                      type="range"
                      aria-label={label}
                      aria-valuetext={text}
                      min={min}
                      max={max}
                      step={step}
                      value={inputs[key]}
                      onChange={(event) =>
                        edit({
                          ...inputs,
                          [key]: event.currentTarget.valueAsNumber,
                        })
                      }
                    />
                  </label>
                );
              },
            )}
          </div>
          <form
            className="econ-form"
            onSubmit={(event) => {
              event.preventDefault();
              save();
            }}
          >
            <input
              aria-label="Scenario name"
              placeholder="Scenario name"
              maxLength={28}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
            <button
              className="ph-btn primary"
              disabled={saved.length >= 4}
              type="submit"
            >
              Save scenario
            </button>
          </form>
          <div role="status" className="ph-muted">
            {message ||
              (saved.length >= 4 ? "Remove one scenario to save another." : "")}
          </div>
        </section>

        <section
          className="ph-card econ-box econ-results"
          data-walkthrough="value-results"
        >
          <div className="econ-line">
            <h2>Year-one projection</h2>
            <span className="ph-chip">Illustrative</span>
          </div>
          <div className="econ-stats" aria-live="polite">
            <div>
              <span>Net capacity value</span>
              <strong className={f.net < 0 ? "econ-loss" : "econ-gain"}>
                {cash.format(f.net)}
              </strong>
            </div>
            <div>
              <span>Return on cost</span>
              <strong>
                {f.roi === null ? "N/A" : whole.format(f.roi) + "%"}
              </strong>
            </div>
            <div>
              <span>Payback</span>
              <strong>
                {f.payback === null
                  ? "None"
                  : f.payback === 0
                    ? "Immediate"
                    : whole.format(f.payback) + " mo"}
              </strong>
            </div>
          </div>
          <div className="econ-ledger">
            <div className="econ-line">
              <span>
                Staff capacity · {whole.format(f.annual)} assisted cases
              </span>
              <strong>{cash.format(f.capacity)}</strong>
            </div>
            <div className="econ-line">
              <span>AI and operations</span>
              <strong>{cash.format(-f.recurring || 0)}</strong>
            </div>
            <div className="econ-line">
              <span>Launch</span>
              <strong>{cash.format(-inputs.launch || 0)}</strong>
            </div>
          </div>
          <TimeImpact inputs={inputs} />
        </section>
      </div>

      <div className="econ-grid econ-secondary">
        <Sensitivity inputs={inputs} />
        <section className="ph-card econ-box">
          <div className="econ-line">
            <h3>Compare scenarios</h3>
            <span className="ph-muted">{saved.length} / 4 saved</span>
          </div>
          <div className="econ-saved">
            {[{ name: "Current", inputs }, ...saved].map(
              ({ name, inputs }, index) => {
                const result = forecast(inputs);
                return (
                  <div key={index} className="econ-scenario">
                    <div>
                      <strong>
                        {name} · {cash.format(result.net)} net
                      </strong>
                      <p className="ph-muted">
                        {whole.format(result.annual)} assisted ·{" "}
                        {hourChange(result.totalHours)} overall
                      </p>
                    </div>
                    {index > 0 && (
                      <div className="econ-line">
                        <button
                          className="econ-link"
                          aria-label={"Load " + name}
                          onClick={() => edit(inputs, name + " loaded.")}
                        >
                          Load
                        </button>
                        <button
                          className="econ-link"
                          aria-label={"Remove " + name}
                          onClick={() => {
                            savedStore.write(
                              JSON.stringify(
                                saved.filter((s) => s.name !== name),
                              ),
                            );
                            setMessage(name + " removed.");
                          }}
                        >
                          Remove
                        </button>
                      </div>
                    )}
                  </div>
                );
              },
            )}
          </div>
          {!saved.length && (
            <p className="ph-muted">
              Save the current assumptions to compare a different rollout.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
