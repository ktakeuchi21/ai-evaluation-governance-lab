CREATE TABLE payer.eligibility_fixtures (
    patient_id TEXT PRIMARY KEY CHECK (patient_id ~ '^syn-[a-z0-9][a-z0-9-]{0,63}$'),
    eligibility TEXT NOT NULL CHECK (eligibility IN ('eligible', 'ineligible', 'unknown')),
    message VARCHAR(500) NOT NULL,
    synthetic BOOLEAN NOT NULL DEFAULT TRUE CHECK (synthetic),
    fixture_version TEXT
);
