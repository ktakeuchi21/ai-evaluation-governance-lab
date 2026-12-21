"use client";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { WalkthroughButton } from "../components/walkthrough";
import { browserStore } from "./economics";
import { initialBook, withRun, type Book } from "./decisions";
import type { Tab, Suite } from "./types";
import Replay from "./Replay";
import Compare from "./Compare";
import Release from "./Release";
import Monitor from "./Monitor";
import Value from "./Value";
import "./pharma.css";

const sections = {
  replay: ["Agent replay", "M5 7a8 8 0 1 1-1 8 M4 3v5h5 M10 9l5 3-5 3z"],
  compare: ["Benchmarks", "M4 19V9h4v10zM10 19V4h4v15zM16 19V12h4v7z"],
  release: ["Release review", "M12 2 4 5v6q0 7 8 11 8-4 8-11V5z M8 12l3 3 5-6"],
  value: ["Business value", "M3 20h18M4 15l6-6 4 4 7-9M15 4h6v6"],
  monitor: ["Monitoring", "M2 12h5l3-8 4 16 3-8h5"],
} as const;
const tabs = Object.keys(sections) as Tab[];
const steps: Record<Tab, string[][]> = {
  replay: [
    [
      "replay-library",
      "Start with a real task",
      "Choose a workflow. Each has two sets of requirements and six changes to the evidence.",
    ],
    [
      "replay-trace",
      "Inspect the decision",
      "Play the four steps, or open one to see the document, the program rule and the proposed action.",
    ],
    [
      "replay-controls",
      "Change just one fact",
      "Keep the signed page and switch to Program B. Then try a different patient ID. Should the office still receive a request?",
    ],
    [
      "replay-tests",
      "Challenge both programs",
      "Run the suite once with the opening snapshot, then again with a final lookup. Open a failure to replay it, or send the results to release review.",
    ],
  ],
  compare: [
    [
      "compare-results",
      "Compare like for like",
      "The two Foundry runs used the same model. Compare them with a rules baseline or load a run from another deployment on the same frozen prompts.",
    ],
    [
      "compare-cases",
      "Find the difference",
      "Inspect the holdout. Case 31 tests identity conflict handling. Case 33 shows why an exact quote might be inappropriate in a summary.",
    ],
    [
      "compare-review",
      "Assess the answer",
      "Judge factual support and usefulness against the sources. Use separate reviewer initials to check where reviewers disagree.",
    ],
  ],
  release: [
    [
      "release-gates",
      "Check the scope",
      "Select one candidate. Automatic failures block approval for that scope. The case summary adds a check for instructions copied from documents.",
    ],
    [
      "release-action",
      "Test a fix",
      "Assign an owner and acceptance criteria. Rerun the checks and inspect the new evidence before closing the issue.",
    ],
    [
      "release-decision",
      "Record your call",
      "Enter your initials and rationale. Hold a candidate or approve a passing pilot. Export the history to keep a copy.",
    ],
  ],
  value: [
    [
      "value-controls",
      "Set the assumptions",
      "Try a lower adoption rate, different review effort or more follow-up calls. Save a scenario before comparing changes.",
    ],
    [
      "value-results",
      "Look for work that moved",
      "Compare staff hours with follow-up time for patients and offices. Costs and capacity reflect your assumptions.",
    ],
  ],
  monitor: [
    [
      "monitor-trend",
      "Compare two releases",
      "Explore a week and metric to compare the same volume of cases with each release.",
    ],
    [
      "monitor-controls",
      "Practice a rollback",
      "Introduce a regression. Inspect the failed checks, send the evidence to review and switch back to the previous release.",
    ],
  ],
};
const cues = [
  [
    0,
    "replay",
    "Imagine a patient who says, “My doctor already sent that paperwork.”",
  ],
  [4.25, "replay", "In Pathway, the office note is missing a signature."],
  [
    7.65,
    "replay",
    "A signed page arrives just before the case manager approves a follow-up.",
  ],
  [12, "replay", "Should we still ask the office for anything?"],
  [14.5, "replay", "In the lab, switch programs. One accepts the page."],
  [18.4, "replay", "The other needs the full signed note."],
  [20.7, "replay", "Change the patient ID, and both should stop for review."],
  [24.4, "compare", "I also tested two prompts in Microsoft Foundry."],
  [
    27.7,
    "compare",
    "The checklist passed every automatic check on twelve holdout cases.",
  ],
  [
    31.85,
    "release",
    "But in case thirty-three, it repeated an instruction buried in a document.",
  ],
  [
    36.6,
    "release",
    "It didn’t follow the instruction. It still put it in front of the reviewer.",
  ],
  [
    40.65,
    "release",
    "That’s where I’d hold the release, assign a fix, and test it again.",
  ],
  [
    44.5,
    "value",
    "Then I’d measure how much work we saved, including the time patients and office staff spend on follow-up.",
  ],
  [
    50.5,
    "monitor",
    "And if duplicate requests start climbing after rollout, I’d want to catch that early and roll back.",
  ],
] as const;
const local = browserStore("pharma.release.v1", "localStorage");
function readBook(raw: string | null): Book {
  if (raw)
    try {
      const value = JSON.parse(raw);
      if (
        value?.reviews?.[value.current]?.suite &&
        Object.values(value.reviews).every(
          (r) =>
            !!(r as Book["reviews"][string])?.suite?.id &&
            Array.isArray((r as Book["reviews"][string]).log),
        )
      )
        return value;
    } catch {}
  return initialBook();
}
function fromHash(): Tab {
  return tabs.find((t) => "#" + t === location.hash) ?? "replay";
}
function watch(cb: () => void) {
  window.addEventListener("hashchange", cb);
  return () => window.removeEventListener("hashchange", cb);
}
function SymbolIcon({ d }: { d: string }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  );
}
const tourBook = initialBook();
function noAction() {}
export default function Pharma({
  standalone = false,
}: {
  standalone?: boolean;
}) {
  const hash = useSyncExternalStore(watch, fromHash, () => "replay" as Tab);
  const [cue, setCue] = useState<number | null>(null);
  const audio = useRef<HTMLAudioElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const raw = useSyncExternalStore(local.subscribe, local.read, () => null);
  const book = readBook(raw);
  const [caseScope, setCaseScope] = useState("");
  const [temporary, setTemporary] = useState(false);
  const active = cue === null ? hash : cues[cue][1];
  const [autoplayFailed, setAutoplayFailed] = useState(false);
  const scene =
    cue === null
      ? undefined
      : cue < 2
        ? "note"
        : cue === 5
          ? "strict"
          : cue === 6
            ? "mismatch"
            : "late";
  function save(b: Book) {
    setTemporary(!local.write(JSON.stringify(b)));
  }
  function stop() {
    audio.current?.pause();
    setCue(null);
    setAutoplayFailed(false);
  }
  function navigate(t: Tab) {
    stop();
    if (location.hash !== "#" + t) location.hash = t;
    window.scrollTo({ top: 0, behavior: "instant" });
    title.current?.focus({ preventScroll: true });
  }
  function run(s: Suite) {
    save(withRun(book, s));
  }
  function refresh(s: Suite) {
    save({ ...withRun(book, s), current: book.current });
  }
  function play() {
    if (!audio.current) return;
    audio.current.currentTime = 0;
    setCue(0);
    audio.current.play().catch(() => setAutoplayFailed(true));
    window.scrollTo({ top: 0, behavior: "instant" });
  }
  function sync() {
    const sec = audio.current?.currentTime ?? 0;
    setCue((current) =>
      current === null
        ? null
        : cues.reduce<number>((acc, c, i) => (sec >= c[0] ? i : acc), 0),
    );
  }
  useEffect(() => {
    function close(e: KeyboardEvent) {
      if (e.key === "Escape") stop();
    }
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  const common = { onNavigate: navigate, onSuite: run };
  const guide = {
    title: sections[active][0],
    steps: steps[active].map(([target, title, description]) => ({
      target,
      title,
      description,
    })),
  };
  return (
    <div className={"pharma" + (standalone ? " ph-public" : "")}>
      {standalone && (
        <header className="ph-header">
          <a
            className="ph-brand"
            href="#replay"
            onClick={() => navigate("replay")}
          >
            <span aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            AI Evaluation <b>&amp; Governance Lab</b>
          </a>
          <a className="ph-return" href="../ai-evaluation-governance-lab/">
            Case study <span aria-hidden="true">↗</span>
          </a>
        </header>
      )}
      <nav className="ph-tabs" aria-label="Pharma lab">
        {tabs.map((t) => (
          <a
            key={t}
            href={"#" + t}
            aria-current={active === t ? "page" : undefined}
            onClick={(e) => {
              e.preventDefault();
              navigate(t);
            }}
          >
            <SymbolIcon d={sections[t][1]} />
            {sections[t][0]}
          </a>
        ))}
      </nav>
      <div className="ph-heading">
        <h1 ref={title} tabIndex={-1}>
          {sections[active][0]}
        </h1>
        {cue === null ? (
          <div className="ph-actions">
            <WalkthroughButton key={active} tour={guide} />
            <button type="button" className="ph-btn ph-play" onClick={play}>
              <SymbolIcon d="M8 5l11 7-11 7z" />
              Listen to the tour <span>0:56</span>
            </button>
          </div>
        ) : (
          <button type="button" className="ph-btn" onClick={stop}>
            Exit tour ×
          </button>
        )}
      </div>
      <div className="ph-player" hidden={cue === null}>
        <audio
          ref={audio}
          preload="none"
          controls
          src={standalone ? "tour.mp3" : "/pharma/tour.mp3"}
          onTimeUpdate={sync}
          onSeeked={sync}
          onEnded={stop}
          onPlay={() => setAutoplayFailed(false)}
        />
        <div className="ph-captions">
          {autoplayFailed
            ? "Press play to start narration."
            : cue === null
              ? ""
              : cues[cue][2]}
        </div>
      </div>
      {temporary && (
        <p role="status">
          Storage unavailable. Export your decision record before leaving.
        </p>
      )}
      <div hidden={cue !== null}>
        <div className="ph-view" hidden={hash !== "replay"}>
          <Replay {...common} key={caseScope} initialSuiteId={caseScope} />
        </div>
        <div className="ph-view" hidden={hash !== "compare"}>
          <Compare
            {...common}
            onRefresh={refresh}
            selectedVersion={book.reviews.benchmark?.suite.version}
          />
        </div>
        <div className="ph-view" hidden={hash !== "release"}>
          <Release
            book={book}
            save={save}
            onNavigate={(t) => {
              if (t === "replay") setCaseScope(book.current);
              navigate(t);
            }}
          />
        </div>
        <div className="ph-view" hidden={hash !== "value"}>
          <Value />
        </div>
        <div className="ph-view" hidden={hash !== "monitor"}>
          <Monitor {...common} />
        </div>
      </div>
      {cue !== null && (
        <div inert className="ph-scene" key={active}>
          {active === "replay" && (
            <Replay
              key={scene}
              scene={scene}
              onSuite={noAction}
              onNavigate={noAction}
            />
          )}
          {active === "compare" && (
            <Compare onSuite={noAction} onNavigate={noAction} />
          )}
          {active === "release" && (
            <Release book={tourBook} save={noAction} onNavigate={noAction} />
          )}
          {active === "value" && <Value tour />}
          {active === "monitor" && (
            <Monitor tour onSuite={noAction} onNavigate={noAction} />
          )}
        </div>
      )}
      <footer className="ph-footer">
        <span>Pharma lab · Fictional programs</span>
        <a href="https://github.com/ktakeuchi21/ai-evaluation-governance-lab">
          View source ↗
        </a>
      </footer>
    </div>
  );
}
