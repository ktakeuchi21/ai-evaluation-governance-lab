# shared-models

Pydantic HTTP/value contracts, kept separate from SQL persistence definitions.

- `domain.py`: existing patient, case, run, tool-call, and evaluation schemas and synthetic IDs.
- `workspace.py`: persisted-record response shapes, case pagination/context, eligibility fixtures,
  documents, and idempotent message requests/receipts for Milestone 2.

Runs/tool calls/evaluations remain schemas only, with no corresponding operational tables or engine.
Orchestrator OpenAPI generates the frontend TypeScript definitions; CI checks for contract drift.
