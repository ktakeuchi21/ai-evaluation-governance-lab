# ADR 0003: Neutral model interface and independent evaluation

- Status: Accepted
- Decision: Use asynchronous text/structured AIProvider methods with a deterministic mock.
  Keep evaluator code separate from orchestration. Reserve awaiting_human states now.
- Reason: Provider choice, execution control, and quality assessment must evolve independently.
  Deterministic code will control tool execution and human approval; model outputs are proposals.
- Consequence: No paid API, real model SDK, or evaluator is required locally. Unsupported
  provider choices report adapter-not-implemented instead of silently using mock inference.
- Future requirement: Durable approvals, policy decisions, event records, and resume semantics
  are needed before implementing governed multi-step actions.
