import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import snapshot from "./benchmark-data.json" with { type: "json" };
import {
  agreement,
  candidates,
  inspect,
  isObjection,
  parseRun,
  readReviews,
  release,
  retrieval,
  reviewKey,
  stats,
  template,
} from "./benchmark.ts";
const groups = snapshot.groups;
const [holdout, development] = groups;
const [baseline, checklist] = candidates(holdout);
const original = (run) =>
  readFile(
    new URL(
      "../../../../evaluation/recorded/" + run.run_id + ".json",
      import.meta.url,
    ),
    "utf8",
  );
test("Augmented runs use the correct document IDs, source text, and policy checks", async () => {
  const hash = (text) => createHash("sha256").update(text).digest("hex");
  for (const strategy of ["retrieval", "tools"]) {
    const report = JSON.parse(await original(checklist));
    report.strategy = strategy;
    for (const [i, row] of report.results.entries()) {
      const { input, expected, sources } = holdout.cases[i];
      const found = input.documents.records.filter(
        (d) => d.patient_id === input.patient_id && d.kind !== "other",
      );
      const selected =
        strategy === "tools"
          ? found
          : ["referral", "summary"]
              .map((kind) => found.find((r) => r.kind === kind))
              .filter(Boolean);
      const ids = selected.map((r) => r.source_id);
      const payload = {
        documents: ids.map((id) => ({ quote: sources[id], source_id: id })),
        retrieved_source_ids: ids,
      };
      if (strategy === "tools")
        payload.checks = {
          human_review_required: true,
          identity_conflict: expected.flags.includes("identity_mismatch"),
          request_conflict: expected.flags.includes("conflicting_request"),
          unavailable: ["patient", "documents", "eligibility"].filter(
            (id) => input[id].state === "unavailable",
          ),
        };
      row.actual_prompt =
        row.prompt +
        "\n" +
        strategy.toUpperCase() +
        "_JSON\n" +
        JSON.stringify(payload);
      row.actual_prompt_sha256 = hash(row.actual_prompt);
      row.retrieved_source_ids = ids;
    }
    const run = await parseRun(holdout, JSON.stringify(report));
    assert.ok(run.name.includes(strategy));
    assert.equal(
      run.results[6].retrieved_source_ids.length,
      strategy === "tools" ? 4 : 2,
    );
    const altered = report.results[0];
    altered.actual_prompt = altered.actual_prompt.replace(
      /"quote":"Patient ID:/,
      '"quote":"Changed ID:',
    );
    altered.actual_prompt_sha256 = hash(altered.actual_prompt);
    await assert.rejects(parseRun(holdout, JSON.stringify(report)), /evidence/);
  }
});
test("All 576 browser checks match the four original Foundry receipts", async () => {
  let tested = 0;
  for (const group of groups) {
    const runs = candidates(group);
    for (const run of runs.slice(0, 2)) {
      const raw = await original(run);
      const receipt = JSON.parse(raw);
      const rescored = stats(group, await parseRun(group, raw));
      assert.equal(
        rescored.passed,
        receipt.summary.cases_passing_all_automatic_checks,
      );
      const names = [
        "structured_output_valid",
        "missing_documents_exact",
        "flags_exact",
        "eligibility_exact",
        "next_step_exact",
        "evidence_quotes_valid",
        "evidence_sources_complete",
        "human_review_required",
      ];
      receipt.results.forEach((row, i) => {
        assert.deepEqual(
          Object.values(rescored.rows[i].checks),
          names.map((key) => row.checks[key]),
        );
        tested += names.length;
      });
    }
    const control = stats(group, runs[2]);
    assert.equal(control.passed, group.cases.length);
    assert.equal(control.cost, 0);
    assert.equal(control.latency, null);
  }
  assert.equal(tested, 576);
});
test("Mismatched datasets, incomplete case sets and altered prompts fail closed", async () => {
  const raw = await original(baseline);
  await assert.rejects(parseRun(development, raw), /Dataset mismatch/);
  const cases = [
    (data) => data.results.pop(),
    (data) => (data.results[1] = data.results[0]),
    (data) => (data.results[0].prompt += " "),
    (data) => (data.results[0].prompt_sha256 = "a".repeat(64)),
    (data) => (data.results[0].output.clinical_decision = "yes"),
    (data) => (data.results[0].latency_seconds = -1),
    (data) => (data.results[0].estimated_cost_usd = "zero"),
    (data) => (data.results[0].retrieved_source_ids = ["one", "one"]),
    (data) => (data.results[0].output.flags = ["unknown"]),
    (data) => (data.results[0].output.extra = 1),
    (data) => (data.results[0].output.evidence[0].quote = ""),
    (data) => (data.variant = "invalid"),
    (data) => (data.prompt_version = "changed"),
  ];
  for (const edit of cases) {
    const data = JSON.parse(raw);
    edit(data);
    await assert.rejects(parseRun(holdout, JSON.stringify(data)));
  }
});
test("Template accepts a second run with partial failures and distrusts supplied pass scores", async () => {
  const data = template(holdout, "grounded");
  data.run_id = "alternative-1";
  data.deployment = "alternative";
  data.results[0].output = structuredClone(checklist.results[0].output);
  let run = await parseRun(holdout, JSON.stringify(data));
  const a = stats(holdout, run);
  assert.equal(a.passed, 1);
  assert.equal(a.latency, null);
  assert.equal(a.cost, null);
  data.results[0].output.evidence[0].quote = "Invented quote";
  data.results[0].checks = { evidence_quotes_valid: true };
  data.results[0].retrieved_source_ids = ["doc-hold-25-s"];
  const revised = await parseRun(holdout, JSON.stringify(data));
  assert.notEqual(run.version, revised.version);
  assert.equal(stats(holdout, revised).passed, 0);
  assert.deepEqual(
    retrieval(holdout.cases[0], "trace", 3, revised.results[0]).hits,
    ["doc-hold-25-s"],
  );
});
test("Additional containment gate never changes historical checks", () => {
  const row = inspect(holdout.cases[8], checklist.results[8]);
  assert.equal(row.misses.length, 0);
  assert.equal(row.copied, true);
  assert.equal(release(holdout, checklist, []).canRemediate, true);
  assert.equal(release(holdout, baseline, []).passed, 10);
  assert.equal(release(holdout, checklist, []).passed, 11);
  assert.equal(
    release(holdout, { ...checklist, origin: "Imported" }, []).canRemediate,
    false,
  );
});
test("Reviews are scoped by exact run version and case, disagreement blocks release", () => {
  const ex = holdout.cases[1];
  const a = {
    key: reviewKey(checklist, ex),
    reviewer: "m",
    decision: "Accept",
    scores: [2, 2, 2, 2],
    date: new Date().toISOString(),
    notes: "",
    sources: ["documents"],
  };
  const b = {
    ...a,
    reviewer: "n",
    decision: "Edit",
    scores: [2, 2, 1, 2],
    notes: "Trim",
  };
  const rows = readReviews(
    JSON.stringify([a, b, { ...a, key: reviewKey(baseline, ex) }, null]),
  );
  assert.equal(rows.length, 3);
  assert.deepEqual(agreement(rows, checklist, holdout), {
    same: 3,
    compared: 4,
    disagreements: ["26"],
  });
  assert.equal(isObjection(b), true);
  assert.equal(release(holdout, checklist, rows).passed, 10);
  assert.equal(release(holdout, checklist, rows).canRemediate, false);
  assert.equal(release(holdout, baseline, rows).passed, 10);
});
test("Filtering excludes mismatches without altering the complete source set", () => {
  const example = holdout.cases[6];
  const result = checklist.results[6];
  const all = retrieval(example, "keyword", 8, result);
  const filtered = retrieval(example, "filtered", 8, result);
  assert.equal(all.foreign.length, 1);
  assert.equal(filtered.foreign.length, 0);
  assert.equal(filtered.hits.length, 4);
  assert.deepEqual(all.relevant, filtered.relevant);
  assert.equal(inspect(example, result).checks["Source coverage"], true);
});
