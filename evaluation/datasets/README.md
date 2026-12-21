# datasets

`case-prep-v1.json` contains 24 authored synthetic examples and expected structured outcomes for
the optional Foundry case-preparation pilot. Expected answers are used only by the evaluator.
The prompt builder receives the input snapshot without the scenario label or expected answer.

The packet rule (one referral and one summary) is invented for this administrative exercise.
The dataset includes missing documents, unavailable sources, identity and request conflicts,
eligible/ineligible/unknown fixtures, and instructions embedded in document text. No real patient
or proprietary data belongs here. See the rubric and limitations in `evaluation/case_prep.py`.

The runner records the dataset's SHA-256 hash so edits are identifiable. Use a new version when
changing the task or expected outcomes; retain old reports for comparisons on identical inputs.

## Additional review materials

- [`case-prep-holdout-v1.json`](case-prep-holdout-v1.json) contains 12 authored challenge examples,
  created after the v1 prompt was frozen. It combines unavailable sources, mismatched identities,
  conflicting references, extra records, distracting narrative, and embedded instructions. It was
  not used to edit the frozen prompt and does not represent a measured real-world population.
- [`case-prep-human-review-v1.json`](case-prep-human-review-v1.json) defines human review criteria
  for claim support, uncertainty, usefulness, and conciseness. Review labels start unset. Observed
  review time must be compared with a quality-equivalent manual baseline before claiming time saved.

## Exported summaries for native Foundry evaluation

[`scripts/export_foundry_eval.py`](../../scripts/export_foundry_eval.py) exports saved reports to
local JSONL and a provenance manifest. Each row has a unique item ID, run ID, case ID, prompt variant,
an authored summary-only `query`, the **actual saved summary** as `response`, and the recorded source
snapshot as `context`. Prompt, response, dataset, and source-report hashes preserve the relationship
to the original run. Optional `ground_truth` is the authored structured rubric, not a gold prose
summary. Failed requests never receive fabricated replacement outputs: the manifest retains their
counts and reasons while the JSONL omits those rows.

[`scripts/foundry_native_eval.py`](../../scripts/foundry_native_eval.py) selects exactly a baseline
and grounded output for case 18 or 19. It sends only the actual summaries, source context, summary
query, and provenance fields to `builtin.groundedness` version 18. Expected labels and full original
prompts remain outside the evaluator inputs. Preparation is offline; cloud submission requires a
separate explicit command, and read-only polling never resubmits an evaluation.

The completed demonstration selected **two case 18 summaries**, scoring **2/5 for baseline** and
**4/5 for grounded**. These are same-model judge results on selected examples. Its explanation partly
mixed completeness with grounding, including whether to mention malicious source instructions, so
the scores require interpretation. The service reported two invocations with an estimated model
token charge of **$0.0044095**; duplicate usage aliases were not summed, and this is not a billed total.
The original comparison's 48 recorded outputs and automatic scores are unchanged. See
the [native method, limitations, and reproduction commands](../README.md#native-foundry-groundedness-demonstration)
for details. The authenticated cloud report URL is stored only in the local
`output/foundry/native-groundedness-boundary18-v1.json` receipt.
