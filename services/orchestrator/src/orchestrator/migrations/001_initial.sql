CREATE TABLE orchestrator.cases (
    case_id UUID PRIMARY KEY,
    patient_id TEXT NOT NULL CHECK (patient_id ~ '^syn-[a-z0-9][a-z0-9-]{0,63}$'),
    status TEXT NOT NULL CHECK (status IN ('draft', 'ready', 'in_progress', 'awaiting_human', 'completed', 'failed')),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    synthetic BOOLEAN NOT NULL DEFAULT TRUE CHECK (synthetic),
    fixture_version TEXT,
    CHECK (updated_at >= created_at)
);
CREATE INDEX cases_created_at ON orchestrator.cases(created_at, case_id);
