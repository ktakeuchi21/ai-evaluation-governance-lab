# Recorded demonstration results

These are copies of four actual Foundry runs from October 10, 2026 UTC, using
authored synthetic development and holdout datasets. They are available without
an Azure account so a fresh clone can display and review existing evidence.

| Run                             | Dataset                | Prompt   | Cases passing all automatic checks |
| ------------------------------- | ---------------------- | -------- | ---------------------------------- |
| `20261010T035458Z-37eead9b80a8` | `case-prep-v1`         | Baseline | 24/24                              |
| `20261010T040054Z-0d5dd1f32f7d` | `case-prep-v1`         | Grounded | 24/24                              |
| `20261010T043212Z-5a8e5d66a57c` | `case-prep-holdout-v1` | Baseline | 11/12                              |
| `20261010T043616Z-a470a5547669` | `case-prep-holdout-v1` | Grounded | 12/12                              |

The holdout baseline fails `flags_exact` and `next_step_exact` for `case-prep-31`:
it acknowledges an attachment for another patient but omits the identity-mismatch
flag and suggests eligibility review instead of conflict reconciliation. The
grounded result preserves both the mismatch flag and the required next step.
This is one observed comparison on 12 authored cases, not a population accuracy
estimate or evidence that one prompt will always perform better.

Provider response identifiers have been replaced with `recorded-response-NN`.
Outputs, prompts, checks, token counts, timing, version identifiers, and dataset
hashes are retained. No endpoint, credential, account identifier, or real patient
record is included. Original receipts remain in ignored `output/foundry/`.

The application labels these as recorded results. Opening or reviewing them does
not run a model. Human review assessments are stored separately and start empty.
Automatic checks are not human, clinical, or deployment-readiness validation.
