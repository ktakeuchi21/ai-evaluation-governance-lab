// Build the public, credential-free snapshot from the four reviewed fixture runs.
// Run with node scripts/generate_benchmark.mjs [--check].
import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { deepStrictEqual, strictEqual } from "node:assert";
import { format } from "prettier";

const load = (name) =>
  readFile(new URL("../evaluation/" + name, import.meta.url), "utf8");
const sha = (text) => createHash("sha256").update(text).digest("hex");
const files = [
  ["20261010T043212Z-5a8e5d66a57c", "20261010T043616Z-a470a5547669"],
  ["20261010T035458Z-37eead9b80a8", "20261010T040054Z-0d5dd1f32f7d"],
];
const { dimensions } = JSON.parse(
  await load("datasets/case-prep-human-review-v1.json"),
);
const groups = [];
for (const ids of files) {
  const runs = await Promise.all(
    ids.map(async (id) => JSON.parse(await load("recorded/" + id + ".json"))),
  );
  const { dataset_version, dataset_sha256, prompt_version } = runs[0];
  const dataset = await load("datasets/" + dataset_version + ".json");
  strictEqual(sha(dataset), dataset_sha256);
  const { examples } = JSON.parse(dataset);
  const cases = examples.map(({ case_id, input, expected, scenario }, i) => {
    strictEqual(input.synthetic, true);
    const snapshots = runs.map((run) => {
      const row = run.results[i];
      strictEqual(row.case_id, case_id);
      strictEqual(sha(row.prompt), row.prompt_sha256);
      return JSON.parse(row.prompt.split("\nSOURCE_SNAPSHOTS_JSON\n")[1]);
    });
    deepStrictEqual(snapshots[0], snapshots[1]);
    deepStrictEqual(input, snapshots[0].case);
    return {
      case_id,
      input,
      expected,
      scenario,
      sources: snapshots[0].evidence_sources,
    };
  });
  const recorded = runs.map((run, i) => {
    strictEqual(run.run_id, ids[i]);
    strictEqual(run.dataset_sha256, dataset_sha256);
    strictEqual(run.prompt_version, prompt_version);
    strictEqual(run.variant, ["baseline", "grounded"][i]);
    strictEqual(run.results.length, cases.length);
    strictEqual(run.deployment, "case-prep-mini");
    return {
      run_id: run.run_id,
      deployment: run.deployment,
      variant: run.variant,
      results: run.results.map(
        ({ case_id, prompt_sha256, output, latency_seconds, usage }) => ({
          case_id,
          prompt_sha256,
          output,
          latency_seconds,
          estimated_cost_usd:
            (usage.input_tokens * 0.25 + usage.output_tokens * 2) / 1e6,
        }),
      ),
    };
  });
  groups.push({
    dataset_version,
    dataset_sha256,
    prompt_version,
    cases,
    recorded,
  });
}
const file = new URL(
  "../apps/web/src/pharma/benchmark-data.json",
  import.meta.url,
);
const json = await format(JSON.stringify({ dimensions, groups }), {
  parser: "json",
});
if (process.argv.includes("--check")) {
  strictEqual(
    sha(await readFile(file, "utf8")),
    sha(json),
    "Regenerate the benchmark snapshot",
  );
} else await writeFile(file, json);
