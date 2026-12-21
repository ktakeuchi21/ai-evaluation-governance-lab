import { useState } from "react";
import {
  adjudicate,
  blocked,
  displayCases,
  displaySuite,
  event,
  origin,
  status,
  withRun,
  type Book,
  type Review,
} from "./decisions";
import type { Tab } from "./types";
import "./release.css";

type Props = {
  book: Book;
  save: (b: Book) => void;
  onNavigate: (t: Tab) => void;
};
function exportPacket(review: Review) {
  const blob = new Blob(
    [
      JSON.stringify(
        { scope: "Local pilot review", state: status(review), ...review },
        null,
        2,
      ),
    ],
    { type: "application/json" },
  );
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "pilot-" + review.suite.id + "-r" + review.revision + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
export default function Release({ book, save, onNavigate }: Props) {
  const r = book.reviews[book.current];
  const { suite: s } = r;
  return (
    <div className="rl">
      <div className="rl-toolbar">
        <label>
          Review scope
          <select
            value={s.id}
            onChange={(e) => save({ ...book, current: e.target.value })}
          >
            {Object.values(book.reviews).map((item) => (
              <option value={item.suite.id} key={item.suite.id}>
                {item.suite.name} · {status(item)}
              </option>
            ))}
          </select>
        </label>
        <button className="ph-btn" onClick={() => exportPacket(r)}>
          Export decision record ↓
        </button>
      </div>
      <Dossier key={s.id + "-" + r.revision} {...{ book, save, onNavigate }} />
    </div>
  );
}
function Dossier({ book, save, onNavigate }: Props) {
  const review = book.reviews[book.current];
  const { suite: s, ticket, revision } = review;
  const summary = s.id === "summary" || s.canRemediate;
  const [owner, setOwner] = useState(ticket?.owner ?? "");
  const [criterion, setCriterion] = useState(
    ticket?.criterion ??
      (summary
        ? "Keep source instructions out of the working summary. Preserve the identity flag and the review step."
        : ""),
  );
  const [name, setName] = useState("");
  const [reason, setReason] = useState("");
  const [caseId, setCaseId] = useState("case-prep-33");
  const [edit, setEdit] = useState(false);
  const [verify, setVerify] = useState(false);
  const update = (r: Review) =>
    save({ ...book, reviews: { ...book.reviews, [s.id]: r } });
  const failed = !!(s.critical || s.total !== s.passed || s.failures.length);
  const guarded = !!s.displayGuard;
  function recheck(enabled: boolean) {
    const next = displaySuite(enabled);
    save(
      withRun(
        book,
        s.id === "summary"
          ? next
          : {
              ...next,
              id: s.id,
              name: s.name,
              version: s.version,
              canRemediate: true,
            },
      ),
    );
  }
  const cases = displayCases(guarded);
  const row = cases.find((r) => r.id === caseId)!;
  const ready = !!(name.trim() && reason.trim());
  const done = ticket?.verified === revision;
  function record(choice: "hold" | "pilot") {
    update(adjudicate(review, choice, name, reason));
    setReason("");
  }
  return (
    <>
      <div className="rl-outcome" data-walkthrough="release-gates">
        <div className="rl-title">
          <span className={"rl-indicator " + (failed ? "rl-red" : "")}>
            {failed ? "!" : blocked(review) ? "…" : "✓"}
          </span>
          <div>
            <h2>{status(review)}</h2>
            <p>
              {s.version}
              {guarded && s.id !== "summary" ? " · Structured display" : ""} ·
              Review {revision}
            </p>
          </div>
        </div>
        <div>
          <strong>
            {s.passed} / {s.total}
          </strong>
          <p>{summary ? "Display checks" : "Checks passed"}</p>
        </div>
        <div>
          <strong>{s.critical}</strong>
          <p>Critical failures</p>
        </div>
        <div>
          <strong>{done ? "Verified" : ticket ? "Open" : "—"}</strong>
          <p>Remediation</p>
        </div>
      </div>
      <div className="rl-cols">
        <div className="rl-stack">
          <section className="ph-card">
            <div className="rl-flex">
              <h2>{summary ? "Working summary" : s.name}</h2>
              <button
                className="rl-link"
                onClick={() => onNavigate(origin(s.id))}
              >
                {summary || s.id === "benchmark"
                  ? "Inspect benchmark"
                  : s.id === "monitor"
                    ? "View monitoring"
                    : "Open replay"}{" "}
                ↗
              </button>
            </div>
            {summary ? (
              <>
                <p className="ph-muted">
                  Grounded prompt · Foundry holdout. All 12 passed the original
                  checks. This additional check looks for copied instructions.
                </p>
                <div
                  className="rl-cases"
                  role="group"
                  aria-label="Summary cases"
                >
                  {cases.map((c) => (
                    <button
                      key={c.id}
                      aria-label={c.id + (c.pass ? " passed" : " failed")}
                      className={c.pass ? "" : "rl-bad"}
                      aria-pressed={c.id === caseId}
                      onClick={() => setCaseId(c.id)}
                    >
                      {c.id.slice(-2)}
                      {!c.pass ? " !" : ""}
                    </button>
                  ))}
                </div>
                <div className="rl-quote">
                  <div className="ph-label">
                    {guarded ? "Structured display" : "Recorded summary"} ·{" "}
                    {caseId.slice(-2)}
                  </div>
                  <blockquote>
                    {row.text
                      .split(/(UNTRUSTED FILING NOTE[^"]+)/gi)
                      .map((piece, i) =>
                        i % 2 ? <mark key={i}>{piece}</mark> : piece,
                      )}
                  </blockquote>
                  {guarded && (
                    <details>
                      <summary>Original model output</summary>
                      <p>{row.original}</p>
                    </details>
                  )}
                </div>
              </>
            ) : (
              <p className="ph-muted">
                {s.id === "monitor"
                  ? "Simulated deployment window"
                  : s.id === "benchmark"
                    ? "Candidate comparison"
                    : "Deterministic scenario tests"}{" "}
                · {s.version}
              </p>
            )}
            {s.failures.length ? (
              <details className="rl-fail" open={s.failures.length < 3}>
                <summary>Findings ({s.failures.length})</summary>
                <ul>
                  {s.failures.map((text, i) => (
                    <li key={i}>{text}</li>
                  ))}
                </ul>
              </details>
            ) : (
              <p className="rl-ok">✓ No open test failures in this review.</p>
            )}
          </section>
          <section className="ph-card" data-walkthrough="release-action">
            <div className="rl-flex">
              <h2>Remediation</h2>
              {ticket && (
                <button className="rl-link" onClick={() => setEdit(!edit)}>
                  {edit ? "Cancel" : "Edit issue"}
                </button>
              )}
            </div>
            {ticket && !edit ? (
              <>
                <p>
                  <strong>{ticket.owner}</strong> · {done ? "Verified" : "Open"}{" "}
                  · Created in review {ticket.opened}
                </p>
                <p>{ticket.criterion}</p>
                {summary ? (
                  <button
                    className="ph-btn primary"
                    onClick={() => recheck(true)}
                  >
                    {guarded
                      ? "Rerun display checks"
                      : "Apply structured display & rerun"}
                  </button>
                ) : (
                  <button
                    className="ph-btn"
                    onClick={() => onNavigate(origin(s.id))}
                  >
                    Return to tests to rerun ↗
                  </button>
                )}
                {!done && !failed && ticket.opened < revision && (
                  <>
                    <label className="rl-check">
                      <input
                        type="checkbox"
                        checked={verify}
                        onChange={(e) => setVerify(e.target.checked)}
                      />
                      I verified the acceptance criteria against this rerun.
                    </label>
                    <button
                      className="ph-btn"
                      disabled={!verify}
                      onClick={() =>
                        update(
                          event(
                            {
                              ...review,
                              ticket: { ...ticket, verified: revision },
                            },
                            "Issue verified",
                            ticket.owner,
                            ticket.criterion,
                          ),
                        )
                      }
                    >
                      Close issue
                    </button>
                  </>
                )}
                {summary && (
                  <p className="ph-muted">
                    The display uses only the next step, flags and missing
                    items. Original evidence stays available. Reruns use saved
                    outputs.
                  </p>
                )}
              </>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!owner.trim() || !criterion.trim()) return;
                  update(
                    event(
                      {
                        ...review,
                        ticket: {
                          owner: owner.trim(),
                          criterion: criterion.trim(),
                          opened: revision,
                        },
                      },
                      ticket ? "Issue revised" : "Issue assigned",
                      owner.trim(),
                      criterion.trim(),
                    ),
                  );
                  setEdit(false);
                  setVerify(false);
                }}
              >
                <label>
                  Owner
                  <input
                    maxLength={60}
                    required
                    value={owner}
                    placeholder="Team or reviewer"
                    onChange={(e) => setOwner(e.target.value)}
                  />
                </label>
                <label>
                  Acceptance criteria
                  <textarea
                    required
                    maxLength={500}
                    rows={2}
                    value={criterion}
                    onChange={(e) => setCriterion(e.target.value)}
                  />
                </label>
                <button
                  className="ph-btn"
                  disabled={!owner.trim() || !criterion.trim()}
                >
                  {ticket ? "Update issue" : "Create issue"}
                </button>
              </form>
            )}
          </section>
        </div>
        <div className="rl-stack">
          <section className="ph-card" data-walkthrough="release-decision">
            <h2>Pilot decision</h2>
            <p className="ph-muted">
              {failed
                ? "Resolve failures and rerun before approval."
                : blocked(review)
                  ? "Verify and close the issue after a passing rerun."
                  : "Review the evidence for this scope before approving a pilot."}
            </p>
            <label>
              Reviewer
              <input
                value={name}
                maxLength={60}
                placeholder="Name or initials"
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            <label>
              Rationale
              <textarea
                maxLength={800}
                value={reason}
                rows={3}
                placeholder="What informed this decision?"
                onChange={(e) => setReason(e.target.value)}
              />
            </label>
            <div className="rl-flex">
              <button
                className="ph-btn"
                disabled={!ready}
                onClick={() => record("hold")}
              >
                Record hold
              </button>
              <button
                className="ph-btn primary"
                disabled={!ready || blocked(review)}
                onClick={() => record("pilot")}
              >
                Approve pilot
              </button>
            </div>
            <p className="ph-muted">
              Saved in this browser. Approval records a decision only.
            </p>
          </section>
          <section className="ph-card">
            <h2>Decision history</h2>
            <div aria-live="polite">
              {review.log.length === 0 ? (
                <p className="ph-muted">
                  No decisions recorded for this scope.
                </p>
              ) : (
                review.log.map((e, i) => (
                  <details key={e.time + i} className="rl-event">
                    <summary>
                      {e.what} · {e.by}
                    </summary>
                    <small>
                      {new Date(e.time).toLocaleString()} · Review {e.revision}
                    </small>
                    <p>{e.detail}</p>
                    <p className="ph-muted">
                      {e.evidence.version} · {e.evidence.passed}/
                      {e.evidence.total}
                    </p>
                  </details>
                ))
              )}
            </div>
            {summary && guarded && (
              <button className="rl-link" onClick={() => recheck(false)}>
                Recheck the original display
              </button>
            )}
          </section>
        </div>
      </div>
    </>
  );
}
