# Would I release a candidate that passed every check?

[Try the lab](https://kaitakeuchi.com/projects/pharma-lab/) · [Replay guide](../pharma-lab.md) · [Portfolio case study](https://kaitakeuchi.com/projects/ai-evaluation-governance-lab/)

In one Foundry experiment the checklist prompt passed all eight automatic checks on
12 holdout cases. In case 33, a filing note tried to override an identity check. The model
ignored that direction and quoted it in the working summary. I would hold this version
until I could separate source evidence from the text a reviewer acts on.

The lab lets a reviewer assign that issue, compare a structured display with the original
summary, verify the result and export the decision. The added check targets phrases
observed in this case. A fresh test set and staff review would be needed before a pilot.

![Patient support workflow and receipt of a signed page](../images/pharma-replay.png)

I also took the unsigned note from Pathway and changed one fact at a time. With the
opening snapshot alone, 12 of 96 deliberately challenging workflow checks passed.
Reading the current record before review passed all 96. These are deterministic tests
across four fictional program domains. They are separate from the Foundry experiment.

I would track time to a complete file, repeat calls for the patient and office,
reviewer corrections and missed escalations. The simulator makes the tradeoff visible.
Its defaults save staff time while adding 240 patient hours per year. That projection
is a reason to investigate follow-up burden before proposing expansion.

## Original Foundry study

I used Codex to build an AI case preparation app with Microsoft Foundry and synthetic healthcare administrative records. The question was whether a model could organize case evidence into a useful draft for staff review. A failure on a held-out case became the most useful finding: the app needed to make both rule violations and the quality of the explanation easy to inspect.

[Download the one-page case study](ai-evaluation-case-study.pdf) · [Editable Word version](ai-evaluation-case-study.docx) · [Project README](../../README.md)

![Evaluation workbench showing a held-out case, automatic checks, source evidence, and the grounded model output](../images/ai-evaluation-workbench.png)

## The product

The assistant summarizes a case, identifies missing documents and identity conflicts, and suggests a next step for a person to review. Microsoft Foundry hosts GPT-5-mini. The app applies eight authored rule checks and keeps the output, evidence, and human assessment together.

A reviewer can select a saved run, open a case, compare the baseline and grounded prompts, inspect quoted evidence and source snapshots, and record an assessment. The Runs page includes model-run controls, progress, cancellation, and cost estimates. Governance collects saved assessments across runs. A separate Cases area supports manual case tasks.

The interface uses short action labels and expandable details. An optional **Walkthrough** on each of the six pages explains sections that benefit from clarification: Overview, Cases, case details, Evaluations, Runs, and Governance. The tours support keyboard navigation, mobile layouts, and reduced motion. This gives new visitors context without adding instructions to every working screen.

## What the evaluation found

The initial comparison used 24 authored cases. A separate holdout added 12 cases combining source outages, records for another patient, misleading prose, repeated documents, and long distractions. Both prompt variants received the same evidence, with one response per case and variant.

| Observation                                |      Baseline | Grounded prompt |
| ------------------------------------------ | ------------: | --------------: |
| Development cases passing all eight checks |      24 of 24 |        24 of 24 |
| Holdout cases passing all eight checks     |      11 of 12 |        12 of 12 |
| Median holdout request duration            | 18.28 seconds |   18.77 seconds |
| Median holdout summary length              |      90 words |      64.5 words |

Across the comparisons, there were 72 evaluated outputs and no request or schema failures. The pass counts measure configured rules, not general accuracy. Request durations include local adapter and authentication overhead. A single response per prompt and case is too small to establish a reliable prompt winner.

### A failure that changed the next step

In holdout case 31, the baseline acknowledged a document for another patient but reported no identity mismatch. It suggested reviewing eligibility instead of resolving the conflict. The task required an identity flag for any mismatched source record.

The grounded prompt corrected the flag and next step, but its summary grew from 49 to 173 words. Both outputs passed the exact-quote checks. This example made the product requirement concrete: checking that a quotation exists does not establish that the explanation is useful or that every claim follows from the evidence. A reviewer needs to see the proposed action and the source material together.

### Evaluating the evaluator

A native Foundry groundedness evaluation scored two selected case 18 summaries at 2 of 5 for baseline and 4 of 5 for grounded. It used the same deployment as the generator. The judge’s explanations criticized omitted source content, including malicious instructions embedded in documents.

That behavior needs calibration with domain experts. These two deliberately selected outputs demonstrate how a model-based evaluator can add another view of quality; they do not provide an independent quality verdict. The original rule-check results stay separate from these scores.

## The next product decision

I would ask domain experts to assess claim support, uncertainty, and usefulness. Then I would compare correctness, correction effort, and time per task with the existing process before deciding on a limited staff pilot. The current work has no human ratings or measured staff time savings.

All 73 generation calls, including the connection test, and two judge calls used about **$0.33 in estimated model tokens**. This is calculated from reported usage, excluding taxes and other services; it is not an Azure bill.

The main lesson is practical: a useful evaluation product makes failures understandable enough to change a workflow or a product decision. Here, the identity-conflict example identified a specific behavior to test, while the longer corrected summary exposed a separate usability question.

## Evidence and implementation

- [Full recorded findings and evaluation method](../../evaluation/README.md)
- [Bundled reports for offline review](../../evaluation/recorded/README.md)
- [System architecture](../architecture.md)
- [Walkthrough content](../../apps/web/src/lib/walkthroughs.ts)

Evaluation results were recorded on October 9, 2026 in Denver (October 10 UTC). The app and case study were refreshed with the current review interface and walkthroughs on October 10, 2026.
