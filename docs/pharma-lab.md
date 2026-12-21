# Pharma lab

[Open the lab](https://kaitakeuchi.com/projects/pharma-lab/) · [Case study](https://kaitakeuchi.com/projects/ai-evaluation-governance-lab/) · [Pathway](https://kaitakeuchi.com/projects/pathway/#scenario/alder)

## Run locally

With Node 24 and the locked dependencies installed, run `npm run dev` and open
[the pharma lab](http://127.0.0.1:3000/pharma). The five views run without the
case services, Azure credentials or a database. **Listen to the tour** plays a
56-second narrated example. Each view also has an on-demand walkthrough.

## Reproduce a release review

1. In **Agent replay**, open patient support case ALD-1042. Its starting point
   is the missing signature in Pathway. A matching signed page arrives before
   approval. Program A accepts the page. Program B requires a complete signed
   note. Switch the patient ID to a mismatch and inspect the hold.
2. Run the 24 checks on the opening snapshot. Open a failure to inspect the
   evidence, repeat with the final lookup and send the results to release review.
   Each task has six evidence states, two sets of rules and a clean or modified
   source. The other tasks cover scientific claims, approved commercial materials
   and safety intake. The fixtures include pre-extracted fields and fictional policies.
3. In **Benchmarks**, compare the two Foundry prompts and the rules template.
   Case 31 shows an identity error. Open Retrieval and compare keyword ranking
   with patient filtering. Separate reviewers can rate the same pair under distinct
   aliases. Compare their scores and dispositions after both drafts are rated.
4. Send the recorded holdout checklist to **Release review**. Case 33 passed all
   eight historical checks. Both summaries quoted an instruction from the source.
   The additional check looks for those specific phrases. Record a hold, create
   an issue with an owner, apply the structured display and inspect the rerun.
   The structured display reads the next step, flags and missing items from the
   original output. It changes only the display. Verify the acceptance criteria,
   close the issue, record a reasoned decision and export the JSON evidence.
5. In **Business value**, save a baseline, vary adoption and follow-up, and compare
   the annual hours moved to patients and offices. Staff capacity uses a loaded
   hourly rate. An extra call incurs time even when it falls outside the budget.
6. In **Monitoring**, inject a late-document regression. Send the incident to
   release review, roll back, then send the new evidence. Inspect both events in
   the history. Each simulated week compares 500 opportunities per version.

## Evidence and limits

| Source                     | What it supports                                                                                                                                |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Four recorded Foundry runs | One deployment, two prompts, 36 cases, 72 outputs. Exact quotes establish source traceability. Factual support requires separate review.        |
| Snapshot vs recheck        | 12/96 vs 96/96 deterministic checks on intentionally changed records. These counts measure the authored rules. There is no population estimate. |
| Human review               | Local aliases, per-case ratings, requested changes and agreement. No completed staff study or authenticated sign-off is implied.                |
| Forecast and rollout       | Adjustable assumptions and simulated incidents. No measured cost savings, patient outcomes or operational deployment.                           |

The static demo reads only bundled fixtures and files selected by the visitor.
Imported model outputs stay in memory. Review notes, decisions, comparisons and
scenario settings use browser storage. Use only the supplied fictional cases.
Clearing site storage removes local records. Keep exported decisions in a safe location.
A pilot approval never authorizes outreach, changes an external system or deploys a model.
The independent local workbench persists its reviews in SQLite.

## Benchmark additional deployments

Preview a matrix offline with Python 3.13 and the project dependencies installed.

```sh
uv run --locked python -m scripts.benchmark_models \
  --deployment case-prep-mini --deployment second-deployment \
  --dataset holdout --variant grounded \
  --strategy direct --strategy retrieval --strategy tools
```

This plans 72 requests and sends zero. Replace the example deployment names
with deployments you own. A live invocation requires Azure CLI authentication,
the Foundry settings described in the README, an explicit `--live` flag,
`--max-requests` covering the plan and `--max-output-tokens` per request.
Use `uv run --locked --env-file .env.foundry python -m scripts.benchmark_models`
for local settings. Review pricing for each deployment first. Request and token
limits do not cap the Azure bill. Reports go to `output/foundry/benchmarks`.
**Add model** imports a full report or provides a JSON template for other runners.

The direct strategy uses the original prompt. Retrieval appends the first
matching referral and summary. Tools adds all matching required records and
read-only checks for unavailable sources, identity and request conflicts.
These variants retain the full input for the quote rubric. The model has no
discretion to execute arbitrary actions. The importer checks the base and
augmented prompts, validates traces, recomputes the eight checks and identifies
the strategy separately. Hashes establish consistency with inputs, while
deployment identity and timing depend on the file producer.

## Rebuild and test

```sh
npm ci
node scripts/generate_benchmark.mjs --check
npm run test:pharma
npm run build:pharma
npx playwright install chromium
node scripts/verify_pharma.mjs http://127.0.0.1:3000/pharma
```

Start the Next.js server first for the browser check. Set
`LAB_BROWSER_CHANNEL=chrome` to use installed Chrome. The static builder writes
to `output/demo/pharma` or an explicit destination passed after `--`. Serve it
at `/projects/pharma-lab/` with HTTP byte ranges for audio seeking. The case
study link points to its sibling project page. No analytics or service URL is
bundled with the static build. The narration uses Kai’s ElevenLabs voice.
